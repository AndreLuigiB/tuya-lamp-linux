"""Lâmpada Tuya (Tramontina T-Smart / Smart Life) pela rede local: motor sem interface.

Pontos de dados desta lâmpada: 20 liga, 21 modo (white/colour), 22 brilho do branco 10-1000, 23 temperatura 0-1000,
24 cor "hhhhssssvvvv" (matiz 0-360, saturação e valor 0-1000), 26 contagem regressiva em segundos.
Medido: ela acompanha bem ~4-5 trocas por segundo; acima disso enfileira e atrasa. Por isso o envio é "o último vale":
quem usa só diz o estado desejado (definir) e uma thread manda o mais recente, no máximo a cada INTERVALO segundos.
"""
import colorsys, glob, json, math, os, random, sys, threading, time

try: import tinytuya
except ImportError:                      # o aplicativo roda no Python do sistema (GTK); o tinytuya mora no .venv do projeto
    sys.path += glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".venv/lib/python3*/site-packages"))
    import tinytuya

CONFIG = os.path.expanduser("~/.config/luzes/config.json")
PASTA_ANIM = os.path.expanduser("~/.config/luzes/animacoes-lampada")
INTERVALO = 0.24                         # s entre envios (~4 por segundo)


def hsv_tuya(rgb, brilho=100):
    """(r,g,b) 0-255 e brilho 0-100 -> texto do ponto 24. O valor (V) da cor também conta como brilho."""
    r, g, b = (max(0, min(255, int(x))) / 255 for x in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    v = max(10, min(1000, round(v * brilho * 10)))
    return "%04x%04x%04x" % (round(h * 360) % 360, round(s * 1000), v)


def para_dps(alvo):
    """Estado desejado -> pontos de dados. alvo: ligado, modo ("cor"|"branco"), rgb, brilho 0-100, temp 0-100."""
    if not alvo.get("ligado", True): return {"20": False}
    brilho = alvo.get("brilho", 100)
    if alvo.get("modo", "cor") == "branco":
        return {"20": True, "21": "white", "22": max(10, min(1000, round(brilho * 10))), "23": max(0, min(1000, round(alvo.get("temp", 50) * 10)))}
    rgb = alvo.get("rgb", (255, 255, 255))
    if max(rgb) * brilho < 255 * 1.0: return {"20": False}          # preto (ou quase): apaga
    return {"20": True, "21": "colour", "24": hsv_tuya(rgb, brilho)}


class Lampada:
    def __init__(self, cfg=None, ao_erro=None):
        self.cfg = cfg or json.load(open(CONFIG))["lampada"]
        self.ao_erro = ao_erro or (lambda txt: None)
        self._alvo = None; self._enviado = {}; self._ev = threading.Event(); self._fim = False; self._dev = None; self._n = 0
        self.envios = 0; self.erros = 0
        threading.Thread(target=self._laco, daemon=True).start()

    def _novo(self, persistente):
        d = tinytuya.BulbDevice(self.cfg["id"], self.cfg["ip"], self.cfg["chave"]); d.set_version(float(self.cfg.get("versao", 3.5)))
        d.set_socketPersistent(persistente); d.set_socketTimeout(3); return d

    def definir(self, **alvo):
        """Estado desejado; volta na hora. Chamadas seguidas: só a última é enviada."""
        self._alvo = alvo; self._ev.set()

    def reenviar_tudo(self): self._enviado = {}

    def estado(self):
        """Pergunta o estado à lâmpada (demora ~0,1-3 s). Devolve os pontos de dados ou None."""
        try:
            r = self._novo(False).status()
            return r.get("dps") if isinstance(r, dict) else None
        except Exception: return None

    def contagem(self, segundos):
        """Contagem regressiva da própria lâmpada: ao fim ela inverte ligado/desligado. 0 cancela."""
        try:
            r = self._novo(False).set_value("26", int(segundos)); return not (isinstance(r, dict) and "Error" in r)
        except Exception: return False

    def fechar(self):
        self._fim = True; self._ev.set()

    def _laco(self):
        while not self._fim:
            self._ev.wait(); self._ev.clear()
            alvo = self._alvo
            if alvo is None or self._fim: continue
            dps = para_dps(alvo)
            novo = {k: v for k, v in dps.items() if self._enviado.get(k) != v}
            if not novo: continue
            try:
                if self._dev is None or self._n >= 150:                 # renova a conexão de tempos em tempos (as respostas não lidas se acumulam)
                    if self._dev: self._dev.close()
                    self._dev = self._novo(True); self._n = 0
                self._dev.set_multiple_values(novo, nowait=True); self._n += 1; self.envios += 1
                self._enviado.update(novo)
                if dps.get("20") is False: self._enviado = {"20": False}      # ao religar, manda modo e cor de novo
            except Exception as e:
                self.erros += 1; self._dev = None; self._enviado = {}
                self.ao_erro(f"Lâmpada não respondeu ({type(e).__name__}). Ela está ligada na tomada e no Wi-Fi?")
                time.sleep(1.0); self._ev.set()                                # tenta de novo
            time.sleep(INTERVALO)


# ---------------------------------------------------------------- animações
def _mist(a, b, f): return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))
def _hsv(h, s=1.0, v=1.0): return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h % 1.0, s, v))

def _respirar(t, p, e):
    f = 0.5 - 0.5 * math.cos(2 * math.pi * t * 0.25 * p["veloc"]); return p["cor"], 4 + 96 * f
def _arcoiris(t, p, e): return _hsv(t * 0.05 * p["veloc"]), 100
def _alternar(t, p, e):
    f = 0.5 - 0.5 * math.cos(2 * math.pi * t * 0.15 * p["veloc"]); return _mist(p["cor"], p["cor2"], f), 100
def _trocar(t, p, e): return (p["cor"] if int(t * 0.5 * p["veloc"]) % 2 == 0 else p["cor2"]), 100
def _vela(t, p, e):
    """Chama calma em duas cores: o brilho passeia devagar entre 68 e 100 % e a cor passeia, também devagar, entre a cor 1 e a cor 2.
    Cada um vai aos poucos até um alvo que muda a cada 1-2,5 s (brilho) ou 2-5 s (cor)."""
    v = max(0.2, p["veloc"])
    if t >= e.get("ate", 0): e["alvo"] = random.uniform(68, 100); e["ate"] = t + random.uniform(1.0, 2.5) / v
    if t >= e.get("ate_c", 0): e["alvo_c"] = random.random(); e["ate_c"] = t + random.uniform(2.0, 5.0) / v
    e["v"] = e.get("v", 85.0) + (e["alvo"] - e.get("v", 85.0)) * 0.3
    e["c"] = e.get("c", 0.0) + (e["alvo_c"] - e.get("c", 0.0)) * 0.15
    return _mist(p["cor"], p.get("cor2", p["cor"]), e["c"]), e["v"]
def _pulso(t, p, e): return p["cor"], (100 if (t * 0.6 * p["veloc"]) % 1.0 < 0.35 else 6)
def _sorteio(t, p, e):
    n = int(t * 0.4 * p["veloc"])
    if e.get("n") != n: e["n"] = n; e["cor"] = _hsv(random.random())
    return e["cor"], 100

PRONTAS = {"Respirar": _respirar, "Arco-íris": _arcoiris, "Duas cores (transição suave)": _alternar, "Duas cores (troca seca)": _trocar,
           "Vela": _vela, "Pulso": _pulso, "Cores sorteadas": _sorteio}
PREFIXO = "★ "

def sequencia(d):
    """Animação criada pelo usuário: passos [{"rgb", "dur" (s), "suave"}], "repetir". suave = vai mudando até a cor do passo seguinte."""
    passos = [x for x in d.get("passos", []) if x.get("dur", 0) > 0]
    total = sum(x["dur"] for x in passos)
    def f(t, p, e):
        if not passos: return (0, 0, 0), 0
        tt = t * p["veloc"]
        if d.get("repetir", True): tt %= total
        elif tt >= total: return tuple(passos[-1]["rgb"]), 100
        for i, x in enumerate(passos):
            if tt < x["dur"]:
                prox = passos[(i + 1) % len(passos)] if (d.get("repetir", True) or i + 1 < len(passos)) else x
                return (_mist(x["rgb"], prox["rgb"], tt / x["dur"]) if x.get("suave") else tuple(x["rgb"])), 100
            tt -= x["dur"]
        return tuple(passos[-1]["rgb"]), 100
    return f

def listar():
    try: return sorted(n[:-5] for n in os.listdir(PASTA_ANIM) if n.endswith(".json"))
    except OSError: return []
def _arq(nome): return os.path.join(PASTA_ANIM, nome.replace("/", "_") + ".json")
def carregar(nome): return json.load(open(_arq(nome)))
def salvar(d):
    os.makedirs(PASTA_ANIM, exist_ok=True)
    with open(_arq(d["nome"]), "w") as f: json.dump(d, f, ensure_ascii=False, indent=1)
def excluir(nome):
    try: os.remove(_arq(nome))
    except OSError: pass

def resolver(p):
    """p["nome"]: uma das PRONTAS, "★ nome salvo" ou, com p["definicao"], a sequência em edição."""
    if p.get("definicao") is not None: return sequencia(p["definicao"])
    if p["nome"].startswith(PREFIXO): return sequencia(carregar(p["nome"][len(PREFIXO):]))
    return PRONTAS[p["nome"]]

def rodar(lamp, parametros, parar, ao_status=None, passo=0.25):
    """Laço da animação. parametros() -> {"nome", "cor", "cor2", "veloc", "brilho" 0-100, ["definicao", "versao"]}."""
    atual = None; estado = {}; t0 = time.monotonic(); marca = t0; n = 0
    while not parar():
        p = parametros(); chave = (p["nome"], p.get("versao"))
        if atual is None or atual[0] != chave: atual = (chave, resolver(p)); estado = {}
        rgb, br = atual[1](time.monotonic() - t0, p, estado)
        lamp.definir(ligado=True, modo="cor", rgb=rgb, brilho=br * p.get("brilho", 100) / 100); n += 1
        agora = time.monotonic()
        if ao_status and agora - marca >= 2.0: ao_status(f"Animação '{p['nome']}' rodando ({n / (agora - marca):.0f} mudanças/s)."); marca = agora; n = 0
        time.sleep(passo)


if __name__ == "__main__":               # teste rápido: python lampada.py [nome da animação] [segundos]
    nome = sys.argv[1] if len(sys.argv) > 1 else "Arco-íris"; dur = float(sys.argv[2]) if len(sys.argv) > 2 else 8
    l = Lampada(ao_erro=print); fim = time.monotonic() + dur
    rodar(l, lambda: {"nome": nome, "cor": (255, 80, 0), "cor2": (0, 60, 255), "veloc": 1.0, "brilho": 100}, lambda: time.monotonic() > fim, print)
    print("envios", l.envios, "erros", l.erros)
