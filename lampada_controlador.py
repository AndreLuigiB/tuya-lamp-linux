#!/usr/bin/env python3
"""Controlador da lâmpada (Tuya / Smart Life) pela rede local: cor, branco, brilho, cores por horário, animações
(prontas e criadas em passos) e sincronia com o teclado AULA (segue a cor que o controlador do teclado publica)."""
import json, os, sys, threading, time, colorsys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib, Gdk, Gio
import cores_ui as C                   # círculo cromático, quadrados de cor e a linha de itens salvos
import lampada as L
import luzes_estado

def c255(cor): return tuple(round(v * 255 / 254) for v in cor)        # o círculo trabalha de 0 a 254
def c254(cor): return tuple(round(v * 254 / 255) for v in cor)
ACOES = [("Cor", "cor"), ("Branco", "branco"), ("Desligar", "desligar")]


class App(Gtk.Application):
    PRONTAS = C.App.PRONTAS
    cor_widget = C.App.cor_widget
    linha_salvos = C.App.linha_salvos

    def __init__(self, lamp=None):
        super().__init__(application_id="br.luigi.LampadaControlador")
        self.cfg_arq = os.path.expanduser("~/.config/luzes/lampada_app.json")
        try: self.cfg = json.load(open(self.cfg_arq))
        except (OSError, ValueError): self.cfg = {}
        unicos = []
        for h in self.cfg.get("horarios", []):
            if h not in unicos: unicos.append(h)
        if "horarios" in self.cfg: self.cfg["horarios"] = unicos
        self.lamp = lamp; self._quieto = True; self.parar = threading.Event(); self.anim_ativa = False
        self._sinc_t = None; self._sinc_visto = None; self._hora_feita = None; self._versao = 0
        self.connect("activate", self.montar)

    def salvar_cfg(self):
        try:
            os.makedirs(os.path.dirname(self.cfg_arq), exist_ok=True)
            json.dump(self.cfg, open(self.cfg_arq, "w"), ensure_ascii=False)
        except OSError: pass
    def dizer(self, txt): GLib.idle_add(self.estado.set_text, txt)

    # ------------------------------------------------------------------ janela
    def montar(self, *_):
        if self.get_windows():                      # já aberto: clicar no ícone de novo só traz a janela para a frente
            self.get_windows()[0].present(); return
        css = Gtk.CssProvider(); css.load_from_data(C.CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        w = Gtk.ApplicationWindow(application=self, title="Lâmpada controlador"); w.set_default_size(640, -1); self.janela = w
        cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8, margin_bottom=8, margin_start=10, margin_end=10); w.set_child(cx)
        self.estado = Gtk.Label(label="Pronto.", xalign=0, wrap=True); self.estado.add_css_class("estado")
        if self.lamp is None:
            try: self.lamp = L.Lampada(ao_erro=self.dizer)
            except (OSError, KeyError, ValueError):
                cx.append(Gtk.Label(label="Lâmpada não configurada. Rode primeiro:  .venv/bin/python configurar_lampada.py", wrap=True)); w.present(); return
        abas = Gtk.Notebook(); cx.append(abas); cx.append(self.estado)
        for nome, f in (("Luz", self.aba_luz), ("Horários", self.aba_horarios), ("Animações", self.aba_animacoes), ("Teclado", self.aba_teclado)):
            abas.append_page(f(), Gtk.Label(label=nome))
        self._quieto = False
        GLib.timeout_add_seconds(15, self.conferir_horarios)
        threading.Thread(target=self.ler_estado_inicial, daemon=True).start()
        w.present()

    def caixa(self): return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=10, margin_bottom=10, margin_start=10, margin_end=10)

    # ------------------------------------------------------------------ aba Luz
    def aba_luz(self):
        c = self.caixa(); m = self.cfg.get("luz", {})
        l = Gtk.Box(spacing=10); l.append(Gtk.Label(label="Lâmpada ligada"))
        self.ligada = Gtk.Switch(active=m.get("ligado", True), valign=Gtk.Align.CENTER); self.ligada.connect("notify::active", lambda *_: self.luz_mudou()); l.append(self.ligada)
        self.modo_rot = Gtk.Label(xalign=1, hexpand=True); self.modo_rot.add_css_class("estado"); l.append(self.modo_rot); c.append(l)
        t = Gtk.Label(xalign=0); t.set_markup("<b>Cor</b> (o \"brilho da cor\" é o brilho da lâmpada no modo cor)"); c.append(t)
        self.modo = m.get("modo", "cor")
        self.cor = self.cor_widget("Cor", *c254(m.get("rgb", (255, 0, 0))), lambda: self.luz_mudou("cor")); c.append(self.cor)
        t = Gtk.Label(xalign=0); t.set_markup("<b>Luz branca</b>"); c.append(t)
        g = Gtk.Grid(row_spacing=4, column_spacing=10); c.append(g)
        self.br_branco = self.escala(g, 0, "Brilho %", 1, 100, m.get("brilho", 100), lambda: self.luz_mudou("branco"))
        self.temp = self.escala(g, 1, "Quente ← temperatura → fria", 0, 100, m.get("temp", 50), lambda: self.luz_mudou("branco"))
        b = Gtk.Button(label="Usar luz branca"); b.connect("clicked", lambda _b: self.luz_mudou("branco")); g.attach(b, 2, 0, 1, 2)
        l = Gtk.Box(spacing=8); l.append(Gtk.Label(label="Desligar sozinha daqui a"))
        self.cont = Gtk.SpinButton.new_with_range(1, 720, 1); self.cont.set_value(30); l.append(self.cont); l.append(Gtk.Label(label="min"))
        b = Gtk.Button(label="Programar"); b.connect("clicked", lambda _b: self.contagem(int(self.cont.get_value()) * 60)); l.append(b)
        b = Gtk.Button(label="Cancelar"); b.connect("clicked", lambda _b: self.contagem(0)); l.append(b); c.append(l)
        c.append(Gtk.Label(label="Para guardar esta luz, dê um nome e salve:", xalign=0))
        c.append(self.linha_salvos("luzes_salvas", "nome (ex.: leitura, filme)", self.luz_atual, self.luz_aplicar))
        self.rotulo_modo(); return c

    def escala(self, grade, linha, rotulo, mn, mx, valor, ao_mudar, passo=1, digitos=0):
        grade.attach(Gtk.Label(label=rotulo, xalign=0), 0, linha, 1, 1)
        e = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, mn, mx, passo); e.set_value(valor); e.set_hexpand(True); e.set_size_request(260, -1)
        e.set_digits(digitos); e.set_draw_value(True); e.connect("value-changed", lambda *_: ao_mudar()); grade.attach(e, 1, linha, 1, 1); return e

    def rotulo_modo(self): self.modo_rot.set_text("modo atual: " + ("cor" if self.modo == "cor" else "luz branca"))
    def luz_atual(self):
        return {"ligado": self.ligada.get_active(), "modo": self.modo, "rgb": list(c255(self.cor.valor())),
                "brilho": int(self.br_branco.get_value()), "temp": int(self.temp.get_value())}
    def luz_aplicar(self, d, enviar=True):
        self._quieto = True
        try:
            self.modo = d.get("modo", "cor"); self.cor.definir(c254(d.get("rgb", (255, 255, 255))))
            self.br_branco.set_value(d.get("brilho", 100)); self.temp.set_value(d.get("temp", 50)); self.ligada.set_active(d.get("ligado", True))
        finally: self._quieto = False
        self.rotulo_modo()
        if enviar: self.luz_mudou()
    def luz_mudou(self, modo=None):
        """Qualquer mudança na aba Luz vai para a lâmpada na hora (e interrompe animação e sincronia)."""
        if self._quieto: return
        if modo:
            self.modo = modo; self.rotulo_modo()
            if not self.ligada.get_active(): self._quieto = True; self.ligada.set_active(True); self._quieto = False
        self.parar_fontes()
        d = self.luz_atual(); self.cfg["luz"] = d; self.salvar_cfg()
        self.lamp.definir(ligado=d["ligado"], modo=d["modo"], rgb=d["rgb"], brilho=100 if d["modo"] == "cor" else d["brilho"], temp=d["temp"])
        self.dizer("Enviado: " + ("desligada." if not d["ligado"] else "cor #%02X%02X%02X." % tuple(d["rgb"]) if d["modo"] == "cor" else f"branco {d['brilho']} %, temperatura {d['temp']}."))
    def contagem(self, seg):
        def tarefa(): self.dizer((f"A lâmpada vai desligar sozinha em {seg // 60} min." if seg else "Contagem cancelada.") if self.lamp.contagem(seg) else "A lâmpada não aceitou a contagem.")
        threading.Thread(target=tarefa, daemon=True).start()
    def ler_estado_inicial(self):
        """Ao abrir, mostra o que a lâmpada está fazendo de verdade (sem mandar nada)."""
        d = self.lamp.estado()
        if not d: self.dizer("Não consegui ler a lâmpada (desligada da tomada ou fora do Wi-Fi?)."); return
        est = {"ligado": bool(d.get("20")), "modo": "branco" if d.get("21") == "white" else "cor",
               "brilho": round(d.get("22", 1000) / 10), "temp": round(d.get("23", 500) / 10)}
        h = d.get("24", "")
        if len(h) == 12:
            hh, ss, vv = int(h[0:4], 16), int(h[4:8], 16), int(h[8:12], 16)
            est["rgb"] = [round(x * 255) for x in colorsys.hsv_to_rgb(hh / 360, ss / 1000, vv / 1000)]
        GLib.idle_add(lambda: (self.luz_aplicar(est, enviar=False), self.dizer("Estado lido da lâmpada."))[0] and False)

    # ------------------------------------------------------------------ aba Horários
    def aba_horarios(self):
        c = self.caixa()
        c.append(Gtk.Label(xalign=0, wrap=True, label="Na hora marcada a lâmpada muda sozinha, todos os dias. Funciona enquanto este programa estiver aberto "
                                                      "(pode ficar minimizado). Na hora marcada, se houver animação ou sincronia com o teclado rodando, ela é parada."))
        self.h_ligado = Gtk.CheckButton(label="Usar os horários", active=self.cfg.get("horarios_ligados", True))
        self.h_ligado.connect("toggled", lambda b: (self.cfg.__setitem__("horarios_ligados", b.get_active()), self.salvar_cfg())); c.append(self.h_ligado)
        self.h_grupo = C.GrupoCores(self, lambda q: self.h_guardar())
        self.h_lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); c.append(self.h_lista)
        l = Gtk.Box(spacing=6)
        b = Gtk.Button(label="+ Adicionar horário"); b.connect("clicked", lambda _b: self.h_novo()); l.append(b)
        b = Gtk.Button(label="Aplicar agora o horário vigente"); b.connect("clicked", lambda _b: self.h_aplicar_vigente()); l.append(b); c.append(l)
        c.append(self.h_grupo.rotulo); c.append(self.h_grupo.roda)
        self.h_refazer(); return c

    def h_novo(self):
        self.cfg.setdefault("horarios", []).append({"ativo": True, "hora": time.strftime("%H:%M"), "acao": "cor", "rgb": [255, 140, 40], "brilho": 80, "temp": 30})
        self.salvar_cfg(); self.h_refazer()
    def h_refazer(self):
        while (f := self.h_lista.get_first_child()) is not None: self.h_lista.remove(f)
        self.h_grupo.quadrados = []; self.h_grupo.ativo = None; self.h_linhas = []
        self._quieto, antes = True, self._quieto
        for i, h in enumerate(self.cfg.get("horarios", [])):
            l = Gtk.Box(spacing=6)
            at = Gtk.CheckButton(active=h.get("ativo", True), tooltip_text="Horário ativo"); l.append(at)
            hh, mm = (h.get("hora", "00:00") + ":0").split(":")[:2]
            sh = Gtk.SpinButton.new_with_range(0, 23, 1); sh.set_value(int(hh or 0)); sh.set_width_chars(2); l.append(sh); l.append(Gtk.Label(label=":"))
            sm = Gtk.SpinButton.new_with_range(0, 59, 1); sm.set_value(int(mm or 0)); sm.set_width_chars(2); l.append(sm)
            ac = Gtk.DropDown.new_from_strings([a for a, _ in ACOES]); ac.set_selected([k for _, k in ACOES].index(h.get("acao", "cor"))); l.append(ac)
            q = self.h_grupo.quadrado(c254(h.get("rgb", (255, 255, 255))), f"cor do horário {i + 1}"); l.append(q)
            l.append(Gtk.Label(label="branco: brilho"))
            br = Gtk.SpinButton.new_with_range(1, 100, 1); br.set_value(h.get("brilho", 80)); br.set_width_chars(3); l.append(br)
            l.append(Gtk.Label(label="temp."))
            te = Gtk.SpinButton.new_with_range(0, 100, 1); te.set_value(h.get("temp", 50)); te.set_width_chars(3); l.append(te)
            x = Gtk.Button(label="✕", tooltip_text="Excluir este horário"); x.connect("clicked", lambda _b, i=i: self.h_excluir(i)); l.append(x)
            for wdg, sinal in ((at, "toggled"), (sh, "value-changed"), (sm, "value-changed"), (ac, "notify::selected"), (br, "value-changed"), (te, "value-changed")):
                wdg.connect(sinal, lambda *_: self.h_guardar())
            self.h_linhas.append((at, sh, sm, ac, q, br, te)); self.h_lista.append(l)
        if not self.h_linhas:
            v = Gtk.Label(label="Nenhum horário ainda.", xalign=0); v.add_css_class("estado"); self.h_lista.append(v)
        self.h_grupo.roda.set_visible(bool(self.h_linhas)); self.h_grupo.rotulo.set_visible(bool(self.h_linhas))
        self._quieto = antes
    def h_guardar(self):
        if self._quieto: return
        self.cfg["horarios"] = [{"ativo": at.get_active(), "hora": "%02d:%02d" % (sh.get_value(), sm.get_value()), "acao": ACOES[ac.get_selected()][1],
                                 "rgb": list(c255(q.valor())), "brilho": int(br.get_value()), "temp": int(te.get_value())}
                                for at, sh, sm, ac, q, br, te in self.h_linhas]
        self.salvar_cfg()
    def h_excluir(self, i):
        self.h_guardar(); del self.cfg["horarios"][i]; self.salvar_cfg(); self.h_refazer()
    def h_executar(self, h):
        self.parar_fontes()                           # o horário manda: para animação e sincronia
        d = {"ligado": h["acao"] != "desligar", "modo": "branco" if h["acao"] == "branco" else "cor", "rgb": h.get("rgb", [255, 255, 255]),
             "brilho": h.get("brilho", 80), "temp": h.get("temp", 50)}
        if h["acao"] == "desligar": d.update(modo=self.modo, rgb=list(c255(self.cor.valor())))
        self.luz_aplicar(d); self.dizer(f"Horário {h['hora']} aplicado ({dict((k, a) for a, k in ACOES)[h['acao']].lower()})."); return True
    def conferir_horarios(self, agora=None):
        agora = agora or time.strftime("%H:%M")
        if self.cfg.get("horarios_ligados", True) and self._hora_feita != agora:
            for h in self.cfg.get("horarios", []):
                if h.get("ativo", True) and h.get("hora") == agora: self._hora_feita = agora; self.h_executar(h); break
        return True
    def h_vigente(self, agora=None):
        """O horário ativo mais recente que já passou (se nenhum passou hoje, o último de ontem)."""
        agora = agora or time.strftime("%H:%M"); hs = sorted((h for h in self.cfg.get("horarios", []) if h.get("ativo", True)), key=lambda h: h["hora"])
        if not hs: return None
        passados = [h for h in hs if h["hora"] <= agora]
        return passados[-1] if passados else hs[-1]
    def h_aplicar_vigente(self):
        h = self.h_vigente()
        if h is None: self.dizer("Não há horário ativo."); return
        self.h_executar(h)

    # ------------------------------------------------------------------ aba Animações
    def aba_animacoes(self):
        rol = Gtk.ScrolledWindow(vexpand=True, min_content_height=520, hscrollbar_policy=Gtk.PolicyType.NEVER)
        c = self.caixa(); rol.set_child(c); m = self.cfg.get("anim", {})
        c.append(Gtk.Label(xalign=0, wrap=True, label="A lâmpada aceita umas 4 mudanças por segundo, então as animações são mais lentas que as do teclado. "
                                                      "As marcadas com ★ são as que você criou abaixo."))
        l = Gtk.Box(spacing=8); l.append(Gtk.Label(label="Animação")); self.an = Gtk.DropDown.new_from_strings([]); self.an.set_hexpand(True); l.append(self.an); c.append(l)
        self.an_refazer(m.get("nome")); self.an.connect("notify::selected", lambda *_: self.an_mudou())
        self.an_grupo = C.GrupoCores(self, lambda q: self.an_mudou() if q in (self.an_cor, self.an_cor2) else self.p_mudou())
        self.an_cor = self.an_grupo.quadrado(c254(m.get("cor", (255, 90, 0))), "Cor 1"); self.an_cor2 = self.an_grupo.quadrado(c254(m.get("cor2", (0, 60, 255))), "Cor 2")
        l = Gtk.Box(spacing=8)
        for w in (self.an_cor, Gtk.Label(label="Cor 1"), self.an_cor2, Gtk.Label(label="Cor 2")): l.append(w)
        d = Gtk.Label(label="← clique no quadrado para ajustar (vale também para os passos abaixo)", xalign=0, hexpand=True); d.add_css_class("estado"); l.append(d); c.append(l)
        c.append(self.an_grupo.rotulo); c.append(self.an_grupo.roda)
        g = Gtk.Grid(row_spacing=4, column_spacing=10); c.append(g)
        self.an_veloc = self.escala(g, 0, "Velocidade", 0.2, 4.0, m.get("veloc", 1.0), self.an_mudou, 0.1, 1)
        self.an_brilho = self.escala(g, 1, "Brilho %", 5, 100, m.get("brilho", 100), self.an_mudou)
        self.an_botao = Gtk.ToggleButton(label="Iniciar animação"); self.an_botao.connect("toggled", self.an_alternar); c.append(self.an_botao)
        c.append(Gtk.Separator())
        t = Gtk.Label(xalign=0, wrap=True); t.set_markup("<b>Criar animação</b>: uma sequência de passos. Cada passo é uma cor e quanto tempo ela fica; "
                                                         "com \"suave\" a cor vai mudando aos poucos até a do passo seguinte. Cor preta = apagada."); c.append(t)
        self.p_lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); c.append(self.p_lista)
        l = Gtk.Box(spacing=6)
        b = Gtk.Button(label="+ Passo"); b.connect("clicked", lambda _b: self.p_novo()); l.append(b)
        self.p_repetir = Gtk.CheckButton(label="Repetir sem parar", active=True); self.p_repetir.connect("toggled", lambda *_: self.p_mudou()); l.append(self.p_repetir)
        self.p_testar = Gtk.ToggleButton(label="Testar na lâmpada", hexpand=True); self.p_testar.connect("toggled", self.an_alternar); l.append(self.p_testar); c.append(l)
        l = Gtk.Box(spacing=6); self.p_nome = Gtk.Entry(placeholder_text="nome da animação", hexpand=True); l.append(self.p_nome)
        for rot, f in (("Salvar", self.p_salvar), ("Abrir a selecionada acima", self.p_abrir), ("Excluir a selecionada", self.p_excluir)):
            b = Gtk.Button(label=rot); b.connect("clicked", lambda _b, f=f: f()); l.append(b)
        c.append(l)
        self.passos = self.cfg.get("passos_em_edicao") or [{"rgb": [255, 0, 0], "dur": 2.0, "suave": True}, {"rgb": [0, 0, 255], "dur": 2.0, "suave": True}]
        self.p_refazer(); return rol

    def an_nomes(self): return list(L.PRONTAS) + [L.PREFIXO + n for n in L.listar()]
    def an_refazer(self, sel=None):
        antes, self._quieto = self._quieto, True
        nomes = self.an_nomes(); self.an.set_model(Gtk.StringList.new(nomes))
        if sel in nomes: self.an.set_selected(nomes.index(sel))
        self._quieto = antes
    def an_nome(self):
        nomes = self.an_nomes(); i = self.an.get_selected(); return nomes[i] if i < len(nomes) else nomes[0]
    def an_parametros(self):
        p = {"nome": self.an_nome(), "cor": c255(self.an_cor.valor()), "cor2": c255(self.an_cor2.valor()),
             "veloc": self.an_veloc.get_value(), "brilho": self.an_brilho.get_value()}
        if self.p_testar.get_active(): p.update(nome="sequência em edição", definicao=self.p_definicao(), versao=self._versao)
        return p
    def an_mudou(self):
        if self._quieto: return
        self._p = self.an_parametros()
        self.cfg["anim"] = {k: (list(v) if isinstance(v, tuple) else v) for k, v in self._p.items() if k in ("nome", "cor", "cor2", "veloc", "brilho")}
        if not self.p_testar.get_active(): self.salvar_cfg()
    def an_alternar(self, botao):
        outro = self.p_testar if botao is self.an_botao else self.an_botao
        if not botao.get_active():
            if not outro.get_active(): self.parar.set()
            botao.set_label("Iniciar animação" if botao is self.an_botao else "Testar na lâmpada"); return
        if outro.get_active(): outro.set_active(False)
        self.parar_sinc(); botao.set_label("Parar animação" if botao is self.an_botao else "Parar o teste")
        self._p = self.an_parametros()
        def tarefa():
            while self.anim_ativa: time.sleep(0.05)                 # espera a anterior terminar
            self.parar.clear(); self.anim_ativa = True
            try: L.rodar(self.lamp, lambda: self._p, self.parar.is_set, ao_status=self.dizer)
            except Exception as e: self.dizer(f"Erro na animação: {type(e).__name__}: {e}"); GLib.idle_add(botao.set_active, False)
            finally: self.anim_ativa = False
            self.dizer("Animação parada.")
        threading.Thread(target=tarefa, daemon=True).start()

    def p_refazer(self):
        while (f := self.p_lista.get_first_child()) is not None: self.p_lista.remove(f)
        self.an_grupo.quadrados = [self.an_cor, self.an_cor2]; self.p_linhas = []
        antes, self._quieto = self._quieto, True
        for i, p in enumerate(self.passos):
            l = Gtk.Box(spacing=6); l.append(Gtk.Label(label=f"{i + 1}.", width_chars=3))
            q = self.an_grupo.quadrado(c254(p["rgb"]), f"Passo {i + 1}"); l.append(q)
            l.append(Gtk.Label(label="fica"))
            du = Gtk.SpinButton.new_with_range(0.3, 600, 0.1); du.set_digits(1); du.set_value(p.get("dur", 2.0)); l.append(du); l.append(Gtk.Label(label="s"))
            su = Gtk.CheckButton(label="suave até o próximo", active=p.get("suave", False)); l.append(su)
            for rot, f, dica in (("↑", lambda i=i: self.p_mover(i, -1), "Subir"), ("↓", lambda i=i: self.p_mover(i, 1), "Descer"), ("✕", lambda i=i: self.p_excluir_passo(i), "Excluir o passo")):
                b = Gtk.Button(label=rot, tooltip_text=dica); b.connect("clicked", lambda _b, f=f: f()); l.append(b)
            du.connect("value-changed", lambda *_: self.p_mudou()); su.connect("toggled", lambda *_: self.p_mudou())
            self.p_linhas.append((q, du, su)); self.p_lista.append(l)
        if self.an_grupo.ativo not in self.an_grupo.quadrados: self.an_grupo.ativar(self.an_cor)
        self._quieto = antes
    def p_ler(self):
        self.passos = [{"rgb": list(c255(q.valor())), "dur": round(du.get_value(), 1), "suave": su.get_active()} for q, du, su in self.p_linhas]
    def p_definicao(self): return {"nome": self.p_nome.get_text().strip(), "tipo": "sequencia", "passos": self.passos, "repetir": self.p_repetir.get_active()}
    def p_mudou(self):
        if self._quieto: return
        self.p_ler(); self._versao += 1; self.cfg["passos_em_edicao"] = self.passos; self.salvar_cfg(); self._p = self.an_parametros()
    def p_novo(self):
        self.p_ler(); self.passos.append({"rgb": [255, 255, 255], "dur": 2.0, "suave": False}); self.p_refazer(); self.p_mudou()
    def p_mover(self, i, d):
        self.p_ler(); j = i + d
        if 0 <= j < len(self.passos): self.passos[i], self.passos[j] = self.passos[j], self.passos[i]; self.p_refazer(); self.p_mudou()
    def p_excluir_passo(self, i):
        self.p_ler()
        if len(self.passos) > 1: del self.passos[i]; self.p_refazer(); self.p_mudou()
    def p_salvar(self):
        self.p_ler(); d = self.p_definicao()
        if not d["nome"]: self.dizer("Digite um nome para a animação."); return
        L.salvar(d); self.an_refazer(L.PREFIXO + d["nome"]); self.an_mudou(); self.dizer(f"Animação '{d['nome']}' salva; ela está na lista de cima com ★.")
    def p_abrir(self):
        n = self.an_nome()
        if not n.startswith(L.PREFIXO): self.dizer("Selecione na lista de cima uma animação com ★ (criada por você)."); return
        d = L.carregar(n[len(L.PREFIXO):]); self.passos = d.get("passos", []); self._quieto = True
        self.p_nome.set_text(d.get("nome", "")); self.p_repetir.set_active(d.get("repetir", True)); self._quieto = False
        self.p_refazer(); self.p_mudou(); self.dizer(f"'{d.get('nome')}' aberta para edição.")
    def p_excluir(self):
        n = self.an_nome()
        if not n.startswith(L.PREFIXO): self.dizer("Só dá para excluir as animações com ★."); return
        L.excluir(n[len(L.PREFIXO):]); self.an_refazer(); self.dizer(f"'{n[len(L.PREFIXO):]}' excluída.")

    # ------------------------------------------------------------------ aba Teclado
    def aba_teclado(self):
        c = self.caixa(); m = self.cfg.get("sinc", {})
        c.append(Gtk.Label(xalign=0, wrap=True, label="A lâmpada segue a luz do teclado: a cor do efeito, do perfil por tecla ou, nas animações em tempo real "
                           "(inclusive música e espelho da tela), a cor do momento. O controlador do teclado precisa estar aberto; é ele que informa a cor. "
                           "Nos efeitos que rodam dentro do teclado (Breath, Spectrum…) a lâmpada fica na cor escolhida, sem acompanhar o movimento; "
                           "com \"Colorful\" ligado ela percorre o arco-íris. Mudanças feitas pelos atalhos Fn do teclado não são vistas."))
        self.sinc = Gtk.ToggleButton(label="Sincronizar com o teclado"); self.sinc.connect("toggled", self.sinc_alternar); c.append(self.sinc)
        g = Gtk.Grid(row_spacing=6, column_spacing=10); c.append(g)
        g.attach(Gtk.Label(label="Seguir", xalign=0), 0, 0, 1, 1)
        self.sinc_modo = Gtk.DropDown.new_from_strings(["Cor dominante (teclas mais acesas)", "Média de todas as teclas"]); self.sinc_modo.set_selected(m.get("modo", 0)); g.attach(self.sinc_modo, 1, 0, 1, 1)
        self.sinc_brilho = self.escala(g, 1, "Brilho da lâmpada %", 5, 100, m.get("brilho", 100), self.sinc_guardar)
        self.sinc_viva = Gtk.CheckButton(label="Cor viva: manter a lâmpada no brilho acima mesmo quando o teclado está fraco (segue só a cor)", active=m.get("viva", True)); c.append(self.sinc_viva)
        self.sinc_apagar = Gtk.CheckButton(label="Apagar a lâmpada quando o teclado apagar", active=m.get("apagar", True)); c.append(self.sinc_apagar)
        for wdg, sinal in ((self.sinc_modo, "notify::selected"), (self.sinc_viva, "toggled"), (self.sinc_apagar, "toggled")): wdg.connect(sinal, lambda *_: self.sinc_guardar())
        self.sinc_rot = Gtk.Label(xalign=0, wrap=True); self.sinc_rot.add_css_class("estado"); c.append(self.sinc_rot)
        return c
    def sinc_guardar(self):
        if self._quieto: return
        self.cfg["sinc"] = {"modo": self.sinc_modo.get_selected(), "brilho": int(self.sinc_brilho.get_value()), "viva": self.sinc_viva.get_active(), "apagar": self.sinc_apagar.get_active()}
        self.salvar_cfg(); self._sinc_visto = None
    def sinc_alternar(self, botao):
        if botao.get_active():
            for b in (self.an_botao, self.p_testar):
                if b.get_active(): b.set_active(False)
            botao.set_label("Parar a sincronia"); self._sinc_visto = None
            self._sinc_t = GLib.timeout_add(200, self.sinc_passo); self.sinc_passo()
        else: self.parar_sinc()
    def parar_sinc(self):
        if self._sinc_t: GLib.source_remove(self._sinc_t); self._sinc_t = None
        if self.sinc.get_active(): self.sinc.set_active(False)
        self.sinc.set_label("Sincronizar com o teclado")
    def parar_fontes(self):
        """Uma coisa por vez manda na lâmpada: mexer na aba Luz para animação e sincronia."""
        for b in (self.an_botao, self.p_testar):
            if b.get_active(): b.set_active(False)
        self.parar_sinc()
    def sinc_alvo(self, e, agora=None):
        """Estado publicado pelo teclado -> estado desejado da lâmpada (ou None se não há o que seguir)."""
        if e is None: return None
        br = self.sinc_brilho.get_value()
        if e.get("arcoiris") and e.get("ligado", True):
            return {"ligado": True, "modo": "cor", "rgb": L._hsv((agora or time.time()) * 0.05), "brilho": br}
        rgb = e["pico"] if self.sinc_modo.get_selected() == 0 else e["media"]
        if not e.get("ligado", True) or max(rgb) < 6:
            return {"ligado": False} if self.sinc_apagar.get_active() else {"ligado": True, "modo": "cor", "rgb": (255, 255, 255), "brilho": 1}
        if self.sinc_viva.get_active(): k = 255 / max(rgb); rgb = [min(255, round(x * k)) for x in rgb]
        return {"ligado": True, "modo": "cor", "rgb": tuple(rgb), "brilho": br}
    def sinc_passo(self):
        e = luzes_estado.ler()
        if e is None: self.sinc_rot.set_text("O controlador do teclado ainda não informou nada: abra-o e escolha um efeito, uma cor ou uma animação."); return True
        if (e["t"], ) == self._sinc_visto and not e.get("arcoiris"): return True
        self._sinc_visto = (e["t"], )
        alvo = self.sinc_alvo(e)
        if alvo: self.lamp.definir(**alvo)
        self.sinc_rot.set_text("Teclado: %s%s → lâmpada %s" % ({"animacao": "animação", "efeito": "efeito", "teclas": "cores por tecla"}.get(e["origem"], e["origem"]),
                               f" \"{e['nome']}\"" if e.get("nome") else "", "apagada" if not alvo.get("ligado", True) else "#%02X%02X%02X" % tuple(int(x) for x in alvo["rgb"])))
        return True


if __name__ == "__main__":
    App().run(sys.argv)
