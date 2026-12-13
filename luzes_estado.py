"""Estado atual da luz do teclado, publicado pelo controlador do teclado para outros programas (a lâmpada) acompanharem.
Arquivo pequeno em $XDG_RUNTIME_DIR (memória), trocado de forma atômica:
  {"t": hora, "origem": "animacao|efeito|teclas", "ligado": bool, "media": [r,g,b], "pico": [r,g,b], "arcoiris": bool, "nome": str}
media = média de todas as teclas (0-255); pico = média das teclas mais acesas (a "cor dominante")."""
import json, os, time

ARQ = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "luzes-teclado.json")
_ultimo = 0.0

def resumo(cores, total=None):
    """cores = {tecla: (r,g,b)} ou lista de (r,g,b). Devolve (media, pico)."""
    v = list(cores.values()) if isinstance(cores, dict) else list(cores)
    n = max(total or len(v), 1)
    if not v: return (0, 0, 0), (0, 0, 0)
    media = tuple(round(sum(c[i] for c in v) / n) for i in range(3))
    acesas = sorted((c for c in v if max(c) > 12), key=max, reverse=True)
    topo = acesas[:max(1, len(acesas) // 4)] if acesas else []
    pico = tuple(round(sum(c[i] for c in topo) / len(topo)) for i in range(3)) if topo else (0, 0, 0)
    return media, pico

def publicar(origem, media, pico=None, ligado=True, arcoiris=False, nome="", intervalo=0.0):
    """intervalo > 0: ignora chamadas mais frequentes que isso (para os quadros de animação)."""
    global _ultimo
    agora = time.time()
    if intervalo and agora - _ultimo < intervalo: return
    _ultimo = agora
    d = {"t": agora, "origem": origem, "ligado": bool(ligado), "media": [int(x) for x in media],
         "pico": [int(x) for x in (pico or media)], "arcoiris": bool(arcoiris), "nome": nome}
    try:
        tmp = ARQ + ".%d" % os.getpid()
        with open(tmp, "w") as f: json.dump(d, f)
        os.replace(tmp, ARQ)
    except OSError: pass

def ler():
    try:
        with open(ARQ) as f: return json.load(f)
    except (OSError, ValueError): return None
