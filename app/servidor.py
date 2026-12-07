"""Servidor local do sistema de escala. Rode: python app/servidor.py  e abra http://localhost:8000"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dados  # noqa: E402
import sugerir  # noqa: E402
import verificar  # noqa: E402

PAGINA = Path(__file__).resolve().parent / "web" / "index.html"


def contexto():
    """Tudo o que a tela precisa para desenhar a lista e a grade."""
    colaboradores = dados.listar_colaboradores()
    ferias_por_id = dados.ferias()
    dias = dados.periodo()
    for c in colaboradores:
        c["situacao"] = {d.isoformat(): dados.situacao(c, d, ferias_por_id) for d in dias}
        c["ferias"] = [[i.isoformat(), f.isoformat()] for i, f in ferias_por_id.get(c["id"], [])]
    return {
        "loja": dados.LOJA,
        "dias": [d.isoformat() for d in dias],
        "cobertura": dados.cobertura_minima(),
        "colaboradores": colaboradores,
        "escala": dados.ler_escala(),
    }


class Handler(BaseHTTPRequestHandler):
    def _responder(self, status, corpo, tipo="application/json; charset=utf-8"):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _corpo(self):
        tamanho = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(tamanho) or b"{}")

    def _executar(self, acao):
        try:
            self._responder(200, acao())
        except ValueError as erro:
            self._responder(400, {"erro": str(erro)})

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._responder(200, PAGINA.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/contexto":
            self._executar(contexto)
        else:
            self._responder(404, {"erro": "não encontrado"})

    def do_POST(self):
        if self.path == "/api/colaboradores":
            self._executar(lambda: dados.gravar_colaborador(self._corpo()))
        elif self.path == "/api/escala":
            def salvar():
                escala = dados.validar_escala(self._corpo().get("trabalham", {}))
                dados.salvar_escala(escala)
                return escala
            self._executar(salvar)
        elif self.path == "/api/verificar":
            # Pontos de atenção da escala em edição (ainda não salva), para a grade mostrar na hora.
            def pontos():
                escala = dados.escala_vazia()
                escala["trabalham"] = self._corpo().get("trabalham", {})
                return verificar.pontos_de_atencao(escala)
            self._executar(pontos)
        elif self.path == "/api/sugerir":
            # Folgas automáticas. Cada semente dá uma sugestão diferente; a tela não salva, o gerente ajusta antes.
            self._executar(lambda: {"trabalham": sugerir.sugerir(semente=int(self._corpo().get("semente", 0)))})
        else:
            self._responder(404, {"erro": "não encontrado"})

    def do_DELETE(self):
        prefixo = "/api/colaboradores/"
        if self.path.startswith(prefixo):
            cid = unquote(self.path[len(prefixo):])
            self._executar(lambda: dados.remover_colaborador(cid) or {"ok": True})
        else:
            self._responder(404, {"erro": "não encontrado"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"Escala 5x2 rodando em http://localhost:{porta}  (Ctrl+C para parar)")
    ThreadingHTTPServer(("127.0.0.1", porta), Handler).serve_forever()
