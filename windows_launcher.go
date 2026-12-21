// Windows x64 self-contained launcher. Uses only the Go standard library.
package main
import (
 "archive/zip"
 "bytes"
 "crypto/sha256"
 _ "embed"
 "fmt"
 "io"
 "os"
 "os/exec"
 "path/filepath"
 "strings"
)
//go:embed payload.zip
var payload []byte
func run() error {
 base:=os.Getenv("LOCALAPPDATA")
 if base=="" {var err error; base,err=os.UserConfigDir(); if err!=nil{return err}}
 root:=filepath.Join(base,"TiviMate Backup Editor Public","Runtime")
 if err:=os.MkdirAll(root,0700);err!=nil{return err}
 hash:=sha256.Sum256(payload)
 dest:=filepath.Join(root,fmt.Sprintf("%x",hash[:10]))
 if _,err:=os.Stat(filepath.Join(dest,".complete"));err!=nil {
   stage,err:=os.MkdirTemp(root,"setup-");if err!=nil{return err};defer os.RemoveAll(stage)
   z,err:=zip.NewReader(bytes.NewReader(payload),int64(len(payload)));if err!=nil{return err}
   for _,f:=range z.File {
    target:=filepath.Join(stage,filepath.FromSlash(f.Name));rel,err:=filepath.Rel(stage,target)
    if err!=nil || rel==".." || strings.HasPrefix(rel,".."+string(os.PathSeparator)) || filepath.IsAbs(rel) {return fmt.Errorf("invalid package path")}
    if f.FileInfo().IsDir(){if err=os.MkdirAll(target,0700);err!=nil{return err};continue}
    if err=os.MkdirAll(filepath.Dir(target),0700);err!=nil{return err}
    r,err:=f.Open();if err!=nil{return err};w,err:=os.OpenFile(target,os.O_CREATE|os.O_EXCL|os.O_WRONLY,0600)
    if err!=nil{r.Close();return err};_,err=io.Copy(w,r);r.Close();w.Close();if err!=nil{return err}
   }
   if err=os.WriteFile(filepath.Join(stage,".complete"),[]byte("ok"),0600);err!=nil{return err}
   if err=os.Rename(stage,dest);err!=nil {if _,e:=os.Stat(filepath.Join(dest,".complete"));e!=nil{return err}}
 }
 cmd:=exec.Command(filepath.Join(dest,"python.exe"),filepath.Join(dest,"desktop.py"))
 cmd.Dir=dest;cmd.Stdout=os.Stdout;cmd.Stderr=os.Stderr
 return cmd.Run()
}
func main(){if err:=run();err!=nil{fmt.Fprintln(os.Stderr,"TiviMate Backup Editor:",err);fmt.Println("Trykk Enter for å avslutte.");fmt.Scanln();os.Exit(1)}}
