// Função mínima usada por tests/test_integration.py::test_cron como alvo
// de um job do Cron. Só escreve "ok" no stdout e sai com código 0.
//
// Pra gerar o cronjob.wasm de novo, a partir deste diretório:
//
//	GOOS=wasip1 GOARCH=wasm go build -trimpath -ldflags="-s -w" -o cronjob.wasm .
package main

import "syscall"

func main() {
	syscall.Write(1, []byte("ok\n"))
}
