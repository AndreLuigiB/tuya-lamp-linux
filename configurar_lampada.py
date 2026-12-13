#!/usr/bin/env python3
"""Descobre a chave local da lâmpada T-Smart e grava ~/.config/luzes/config.json.
Uso:  .venv/bin/python configurar_lampada.py <ACCESS_ID> <ACCESS_SECRET> [regiao: us|us-e|eu|eu-w|in|sg|cn]
      .venv/bin/python configurar_lampada.py            (repete com as chaves já guardadas)
As chaves de nuvem ficam só no seu PC, em ~/.config/luzes/tuya_nuvem.json com permissão 600.
Se a região informada não tiver aparelhos, o programa confere sozinho as outras e diz o que encontrou em cada uma."""
import json, os, sys, tinytuya

PASTA = os.path.expanduser("~/.config/luzes"); NUVEM = os.path.join(PASTA, "tuya_nuvem.json"); CONFIG = os.path.join(PASTA, "config.json")
REGIOES = [("us", "Western America"), ("us-e", "Eastern America"), ("eu", "Central Europe"), ("eu-w", "Western Europe"),
           ("in", "India"), ("sg", "Singapore"), ("cn", "China")]

def guardar(arq, dados):
    os.makedirs(PASTA, exist_ok=True)
    with open(os.open(arq, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: json.dump(dados, f, indent=1)
    os.chmod(arq, 0o600)

if len(sys.argv) >= 3:
    aid, sec = sys.argv[1:3]; reg = sys.argv[3] if len(sys.argv) > 3 else "us"
elif os.path.isfile(NUVEM):
    n = json.load(open(NUVEM)); aid, sec, reg = n["id"], n["secret"], n.get("regiao", "us")
    print("Usando as chaves guardadas em", NUVEM)
else: sys.exit(__doc__)
if reg not in dict(REGIOES): sys.exit(f"Região desconhecida: {reg}. Use uma de: " + ", ".join(r for r, _ in REGIOES))
guardar(NUVEM, {"id": aid, "secret": sec, "regiao": reg})

def consultar(regiao):
    """(lista de aparelhos, None) ou (None, texto do erro) para um centro de dados."""
    try:
        nuvem = tinytuya.Cloud(apiRegion=regiao, apiKey=aid, apiSecret=sec)
        if getattr(nuvem, "error", None): return None, str(nuvem.error.get("Payload") or nuvem.error.get("Error") or nuvem.error)
        r = nuvem.getdevices()
    except Exception as e: return None, f"{type(e).__name__}: {e}"
    if isinstance(r, list): return r, None
    return None, str(r.get("Payload") or r.get("Error") or r) if isinstance(r, dict) else str(r)

devs, achada, entrou_em = None, None, []
for regiao, nome in [(reg, dict(REGIOES)[reg])] + [x for x in REGIOES if x[0] != reg]:
    lista, erro = consultar(regiao)
    if erro: print(f"  {regiao:5} ({nome}): não aceitou as chaves: {erro[:110]}")
    else:
        entrou_em.append(regiao); print(f"  {regiao:5} ({nome}): chaves aceitas, {len(lista)} aparelho(s) vinculado(s)")
        if lista: devs, achada = lista, regiao; break

if not devs:
    if entrou_em:
        sys.exit(f"""
As chaves funcionam (centro de dados: {', '.join(entrou_em)}), mas o projeto não tem NENHUM aparelho vinculado.
Falta vincular a conta do aplicativo ao projeto:
  1. Em iot.tuya.com abra o projeto -> aba "Devices" -> "Link App Account" (ou "Link Tuya App Account") -> "Add App Account".
  2. Vai aparecer um código QR. No aplicativo da lâmpada: aba "Eu"/"Perfil" -> ícone de leitura de QR no canto de cima -> leia e confirme.
  3. A conta deve aparecer na lista com a quantidade de aparelhos, e a lâmpada em "All Devices".
     Confira também o centro de dados escolhido no canto de cima dessa página: tem de ser um dos que aceitaram as chaves.
  4. Rode de novo, sem argumentos:  .venv/bin/python configurar_lampada.py
Se o aplicativo T-Smart não tiver leitor de QR ou recusar o código, remova a lâmpada dele e pareie-a no aplicativo "Smart Life"
(mesma fabricante da plataforma), que aceita esse vínculo; depois repita os passos.""")
    sys.exit("""
Nenhum centro de dados aceitou as chaves. Confira se copiou o Access ID e o Access Secret inteiros (página "Overview" do projeto)
e se o projeto tem os serviços "IoT Core" e "Authorization Token Management" ativos (aba "Service API").""")

if achada != reg: guardar(NUVEM, {"id": aid, "secret": sec, "regiao": achada}); print(f"Região correta: {achada} (guardada para as próximas vezes).")
print("Procurando os aparelhos na rede local (15 s)…")
scan = tinytuya.deviceScan(False, 15)
por_id = {v.get("gwId"): ip for ip, v in scan.items()}
for d in devs:
    print(" ", d["id"], "|", d.get("name"), "|", d.get("product_name"), "| ip:", por_id.get(d["id"], "não achado na rede"))
lamp = next((d for d in devs if d["id"] in por_id), devs[0])
ip = por_id.get(lamp["id"], "")
guardar(CONFIG, {"lampada": {"id": lamp["id"], "ip": ip, "chave": lamp["key"], "versao": float(scan.get(ip, {}).get("version", 3.5))}})
print("Gravado:", CONFIG, "->", lamp.get("name"))
if not ip: print("Atenção: a lâmpada não respondeu na rede local (está com energia e no mesmo Wi-Fi do computador?). "
                 "A chave já ficou guardada; rode de novo, sem argumentos, quando ela estiver ligada, para gravar o endereço.")
