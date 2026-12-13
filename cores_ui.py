"""Peças de cor da interface (vieram do controlador do teclado AULA F108 Pro, projeto aula-f108-pro-linux):
quadrados de cor, um círculo cromático compartilhado por grupo e a linha "nome + Salvar + lista + Carregar + Excluir"."""
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, GLib, Gdk

def _(texto): return texto          # interface só em português (por enquanto)

CSS = b".estado{font-size:12px;opacity:.75;} .titulo{font-weight:bold;}"


class Quadrado(Gtk.DrawingArea):
    """Quadrado de uma cor. Clicar nele faz o círculo cromático do grupo passar a ajustar esta cor."""
    def __init__(self, grupo, cor, nome="", lado=28):
        super().__init__()
        self.grupo, self.cor, self.nome, self._exato = grupo, tuple(cor), nome, None
        self.set_content_width(lado + 16); self.set_content_height(lado + 6); self.set_valign(Gtk.Align.CENTER)
        self.set_tooltip_text((nome + ": " if nome else "") + _("clique para ajustar esta cor no círculo"))
        self.set_cursor(Gdk.Cursor.new_from_name("pointer")); self.set_draw_func(self._desenhar)
        g = Gtk.GestureClick(); g.connect("pressed", lambda *_: grupo.ativar(self)); self.add_controller(g)
    def _desenhar(self, _a, cr, w, h):
        ativo = self.grupo.ativo is self
        cr.set_source_rgb(*(v / 254 for v in self.cor)); cr.rectangle(5, 5, w - 10, h - 10); cr.fill()
        cr.set_source_rgb(.45, .45, .5); cr.set_line_width(1); cr.rectangle(5.5, 5.5, w - 11, h - 11); cr.stroke()
        if ativo:                                              # moldura azul grossa, separada da cor por uma folga, visível em tema claro e escuro
            cr.set_source_rgb(.21, .52, .89); cr.set_line_width(3); cr.rectangle(1.5, 1.5, w - 3, h - 3); cr.stroke()
    def valor(self): return self.cor                                   # (r, g, b) de 0 a 254
    def definir(self, cor):
        """Troca a cor sem avisar ninguém (uso do programa: carregar um perfil, abrir uma animação…)."""
        self.cor = tuple(max(0, min(254, int(v))) for v in cor); self._exato = None; self.queue_draw()
        if self.grupo.ativo is self: self.grupo.mostrar(self)
    # mesma interface do antigo botão de cor (valores de 0 a 1), para a aba Criar
    def get_rgba(self):
        if self._exato is not None: return self._exato
        r = Gdk.RGBA(); r.red, r.green, r.blue, r.alpha = self.cor[0] / 254, self.cor[1] / 254, self.cor[2] / 254, 1.0; return r
    def set_rgba(self, rgba):
        self.definir(tuple(round(v * 254) for v in (rgba.red, rgba.green, rgba.blue))); self._exato = rgba


class GrupoCores:
    """Um círculo cromático só para várias cores: cada cor é um Quadrado, e clicar num quadrado escolhe qual está sendo ajustada."""
    def __init__(self, app, ao_mudar, compacto=False):
        self.ao_mudar, self.ativo, self.quadrados, self._quieto = ao_mudar, None, [], True
        self.rotulo = Gtk.Label(xalign=0, wrap=True); self.rotulo.add_css_class("titulo")
        self.roda = app.cor_widget("Cor", 254, 254, 254, self._da_roda, compacto=compacto)
        self._quieto = False
    def quadrado(self, cor, nome=""):
        q = Quadrado(self, cor, nome); self.quadrados.append(q)
        if self.ativo is None: self.ativar(q)
        return q
    def mostrar(self, q):
        self._quieto = True
        try: self.roda.definir(q.cor)
        finally: self._quieto = False
    def ativar(self, q):
        self.ativo = q; self.rotulo.set_text(_("Ajustando:") + " " + (q.nome or _("cor"))); self.mostrar(q)
        for x in self.quadrados: x.queue_draw()
    def _da_roda(self):
        if self._quieto or self.ativo is None: return
        self.ativo.cor = self.roda.valor(); self.ativo._exato = None; self.ativo.queue_draw(); self.ao_mudar(self.ativo)
    def escolher(self, q, cor):
        """O mesmo que o usuário clicar no quadrado e escolher a cor no círculo (avisa quem usa o grupo)."""
        self.ativar(q); q.definir(cor); self.ao_mudar(q)


class App:
    """Métodos para o aplicativo usar (App.cor_widget, App.linha_salvos, App.PRONTAS)."""
    PRONTAS = [("Vermelho", (254, 0, 0)), ("Laranja", (254, 90, 0)), ("Amarelo", (254, 220, 0)), ("Verde", (0, 254, 0)),
               ("Ciano", (0, 254, 254)), ("Azul", (0, 0, 254)), ("Roxo", (130, 0, 254)), ("Rosa", (254, 0, 130)),
               ("Branco", (254, 254, 254)), ("Branco quente", (254, 180, 100)), ("Apagado", (0, 0, 0))]

    def linha_salvos(self, chave, dica, obter, aplicar):
        """Linha "nome + Salvar + lista + Carregar + Excluir": guarda ajustes com nome em self.cfg[chave]."""
        cx = Gtk.Box(spacing=6)
        nome = Gtk.Entry(placeholder_text=_(dica), hexpand=True); cx.append(nome)
        lista = Gtk.DropDown.new_from_strings(sorted(self.cfg.get(chave, {})))
        def nomes(): return sorted(self.cfg.get(chave, {}))
        def refazer(sel=None):
            lista.set_model(Gtk.StringList.new(nomes()))
            if sel in nomes(): lista.set_selected(nomes().index(sel))
        def atual():
            i = lista.get_selected(); return nomes()[i] if i < len(nomes()) else None
        def salvar(*_a):
            n = nome.get_text().strip()
            if not n: self.dizer(_("Digite um nome para salvar.")); return
            self.cfg.setdefault(chave, {})[n] = obter(); self.salvar_cfg(); refazer(n); self.dizer(_("'{nome}' salvo.").format(nome=n))
        def carregar(*_a):
            n = atual()
            if n is None: self.dizer(_("Nada salvo ainda.")); return
            nome.set_text(n); aplicar(self.cfg[chave][n]); self.dizer(_("'{nome}' carregado.").format(nome=n))
        def excluir(*_a):
            n = atual()
            if n is None: return
            del self.cfg[chave][n]; self.salvar_cfg(); refazer(); self.dizer(_("'{nome}' excluído.").format(nome=n))
        for rot, f in (("Salvar", salvar),): b = Gtk.Button(label=_(rot)); b.connect("clicked", f); cx.append(b)
        cx.append(lista)
        for rot, f in (("Carregar", carregar), ("Excluir", excluir)): b = Gtk.Button(label=_(rot)); b.connect("clicked", f); cx.append(b)
        cx.nome, cx.lista, cx.salvar, cx.carregar, cx.excluir = nome, lista, salvar, carregar, excluir
        return cx

    def cor_widget(self, rotulo, r, g, b, ao_mudar, compacto=False):
        """Círculo cromático (matiz = ângulo, saturação = raio), brilho e cores prontas.
        compacto=True: tudo empilhado numa coluna estreita (círculo, amostra, código #RRGGBB, brilho, cores prontas), para ficar ao lado de um editor."""
        import colorsys, math, cairo
        R = 80
        est = {"h": 0.0, "s": 0.0, "v": 1.0}
        h, s_, v = colorsys.rgb_to_hsv(r / 254, g / 254, b / 254); est.update(h=h, s=s_, v=v if v else 1.0)
        buf = bytearray(4 * 2 * R * 2 * R)
        for y in range(2 * R):
            for x in range(2 * R):
                dx, dy = x - R, y - R; d = math.hypot(dx, dy)
                if d <= R:
                    rr, gg, bb = colorsys.hsv_to_rgb((math.atan2(dy, dx) / (2 * math.pi)) % 1.0, d / R, 1.0)
                    i = 4 * (y * 2 * R + x); buf[i:i + 4] = bytes((int(bb * 255), int(gg * 255), int(rr * 255), 255))
        roda = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, 2 * R, 2 * R)
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        topo = Gtk.Box(spacing=6 if compacto else 12, orientation=Gtk.Orientation.VERTICAL if compacto else Gtk.Orientation.HORIZONTAL); caixa.append(topo)
        area = Gtk.DrawingArea(); area.set_content_width(2 * R); area.set_content_height(2 * R); area.set_halign(Gtk.Align.CENTER); topo.append(area)
        direita = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, hexpand=not compacto, valign=Gtk.Align.CENTER); topo.append(direita)
        amostra = Gtk.DrawingArea(); amostra.set_content_height(40); direita.append(amostra)
        campos = Gtk.Box(spacing=4); direita.append(campos)
        spins = []
        for nome in "RGB":
            sp = Gtk.SpinButton.new_with_range(0, 254, 1); sp.set_width_chars(3); spins.append(sp)
            if not compacto: campos.append(Gtk.Label(label=nome)); campos.append(sp)       # na versão compacta só o código #RRGGBB
        hexa = Gtk.Entry(max_width_chars=7, width_chars=7, placeholder_text="#RRGGBB", hexpand=compacto); campos.append(hexa)
        travado = {"v": False}
        direita.append(Gtk.Label(label=_("Brilho da cor"), xalign=0))
        esc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); esc.set_value(est["v"] * 100); esc.set_draw_value(False); direita.append(esc)

        def rgb():
            r_, g_, b_ = colorsys.hsv_to_rgb(est["h"], est["s"], est["v"]); return (round(r_ * 254), round(g_ * 254), round(b_ * 254))
        def atualizar(avisar=True):
            travado["v"] = True
            c = rgb()
            for sp, x in zip(spins, c): sp.set_value(x)
            if not hexa.has_focus(): hexa.set_text("#%02X%02X%02X" % c)
            travado["v"] = False
            area.queue_draw(); amostra.queue_draw()
            if avisar: ao_mudar()
        def desenha_roda(_a, cr, w, h):
            cr.set_source_surface(roda, 0, 0); cr.arc(R, R, R, 0, 2 * math.pi); cr.fill()
            cr.set_source_rgba(0, 0, 0, 1 - est["v"]); cr.arc(R, R, R, 0, 2 * math.pi); cr.fill()
            ang = est["h"] * 2 * math.pi; px, py = R + est["s"] * R * math.cos(ang), R + est["s"] * R * math.sin(ang)
            cr.set_line_width(2); cr.set_source_rgb(1, 1, 1); cr.arc(px, py, 6, 0, 2 * math.pi); cr.stroke()
            cr.set_source_rgb(0, 0, 0); cr.arc(px, py, 7.5, 0, 2 * math.pi); cr.stroke()
        def desenha_amostra(_a, cr, w, h):
            r_, g_, b_ = rgb(); cr.set_source_rgb(r_ / 254, g_ / 254, b_ / 254); cr.rectangle(0, 0, w, h); cr.fill()
        area.set_draw_func(desenha_roda); amostra.set_draw_func(desenha_amostra)
        def mover(x, y):
            dx, dy = x - R, y - R
            est["s"] = min(1.0, math.hypot(dx, dy) / R); est["h"] = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
            atualizar()
        clique = Gtk.GestureClick(); clique.connect("pressed", lambda g, n, x, y: mover(x, y)); area.add_controller(clique)
        arrasto = Gtk.GestureDrag()
        def ao_arrastar(g, dx, dy):
            ok, x0, y0 = g.get_start_point(); mover(x0 + dx, y0 + dy)
        arrasto.connect("drag-update", ao_arrastar); area.add_controller(arrasto)
        esc.connect("value-changed", lambda e: (est.update(v=e.get_value() / 100), atualizar()))

        def definir(rgb_):
            h_, s2, v2 = colorsys.rgb_to_hsv(*(max(0, min(254, c)) / 254 for c in rgb_))
            est.update(h=h_ if v2 else est["h"], s=s2 if v2 else 0.0, v=v2); esc.set_value(v2 * 100); atualizar(False)
        def ao_digitar_rgb(_sp):
            if travado["v"]: return
            definir(tuple(int(sp.get_value()) for sp in spins)); ao_mudar()
        for sp in spins: sp.connect("value-changed", ao_digitar_rgb)
        def ao_digitar_hex(e):
            t = e.get_text().strip().lstrip("#")
            if len(t) == 6:
                try: c = tuple(min(254, int(t[i:i + 2], 16)) for i in (0, 2, 4))
                except ValueError: return
                definir(c); ao_mudar()
        hexa.connect("changed", lambda e: None if travado["v"] else ao_digitar_hex(e))
        faixa = Gtk.Grid(row_spacing=4, column_spacing=4, halign=Gtk.Align.CENTER if compacto else Gtk.Align.START); caixa.append(faixa)
        por_linha = 6 if compacto else len(self.PRONTAS)
        for i, (nome, cor) in enumerate(self.PRONTAS):
            bt = Gtk.DrawingArea(); bt.set_content_width(26); bt.set_content_height(26); bt.set_tooltip_text(_(nome))
            def pinta(_a, cr, w, h, cor=cor):
                cr.set_source_rgb(*(c / 254 for c in cor)); cr.rectangle(0, 0, w, h); cr.fill()
                cr.set_source_rgb(.5, .5, .55); cr.set_line_width(1); cr.rectangle(.5, .5, w - 1, h - 1); cr.stroke()
            bt.set_draw_func(pinta)
            gc = Gtk.GestureClick(); gc.connect("pressed", lambda g, n, x, y, cor=cor: (definir(cor), ao_mudar())); bt.add_controller(gc)
            faixa.attach(bt, i % por_linha, i // por_linha, 1, 1)
        caixa.valor = rgb; caixa.definir = definir
        atualizar(False)
        return caixa
