"""Tabla: modelo, editor, arrastre de bordes, PDF/SVG y guardado."""
from __future__ import annotations

import re
import sys
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core  # noqa: E402
from core import make_table, resize_table, table_bounds, validate_document, save_project, load_project  # noqa: E402
from pdf_export import export_project_pdf  # noqa: E402

_clock = [1000]


def tick():
    _clock[0] += 1000
    return _clock[0]


def sample():
    # Cabecera propia (y=200-230) y tres filas de celdas (230-320).
    t = make_table(200, 200, rows=3, cols=2, title='MANGUERA BOTONERA')
    t['table_header'] = ['NUMERO DE CABLE', 'DESCRIPCION']
    t['table_cells'] = [['1', '24v'], ['2', 'paro+'], ['3', 'marcha']]
    return t


class TableModel(unittest.TestCase):
    def test_bounds_and_resize_keep_text(self):
        t = sample()
        self.assertEqual(table_bounds(t), ([200, 350, 500], [200, 230, 260, 290, 320]))
        resize_table(t, 4, 3)
        self.assertEqual(len(t['table_rows']), 4)
        self.assertEqual(t['table_cells'][0], ['1', '24v', ''])
        self.assertEqual(t['table_header'], ['NUMERO DE CABLE', 'DESCRIPCION', ''])
        resize_table(t, 2, 1)
        self.assertEqual(t['table_cells'], [['1'], ['2']])

    def test_show_hide_title_and_header(self):
        t = sample()
        texts = lambda: [s[3] for s in core.table_shapes(t) if s[0].startswith('text')]
        self.assertIn('MANGUERA BOTONERA', texts())
        self.assertIn('DESCRIPCION', texts())
        t['table_show_header'] = False
        t['table_show_title'] = False
        self.assertEqual(table_bounds(t)[1], [200, 230, 260, 290])
        self.assertNotIn('DESCRIPCION', texts())
        self.assertNotIn('MANGUERA BOTONERA', texts())
        self.assertIsNone(core.table_title_box(t))
        core.check_table(t)

    def test_bold_cells_header_and_title(self):
        t = sample()
        t['table_header_bold'] = [True, False]
        t['table_bold'] = [[False, True], [False, False], [False, False]]
        t['table_title_bold'] = True
        core.check_table(t)
        bold = {s[3] for s in core.table_shapes(t) if s[0].startswith('text') and s[-1] == core.BOLD}
        self.assertEqual(bold, {'NUMERO DE CABLE', '24v', 'MANGUERA BOTONERA'})
        with tempfile.TemporaryDirectory() as tmp:
            doc = core.new_document()
            doc['elements'] = [t]
            core.export_svg(doc, Path(tmp) / 'b.svg')
            self.assertIn('font-weight="bold"', (Path(tmp) / 'b.svg').read_text(encoding='utf-8'))
            project = core.new_project('B')
            project['sheets'][0]['elements'] = [t]
            export_project_pdf(project, Path(tmp) / 'b.pdf')
            raw = (Path(tmp) / 'b.pdf').read_bytes()
            body = b''.join(zlib.decompress(m) for m in
                            re.findall(rb'stream\r?\n(.*?)\r?\nendstream', raw, re.S) if m[:1] == b'x')
            self.assertIn(b'/F2', body, 'usa la fuente negrita del PDF')

    def test_validation(self):
        doc = core.new_document()
        t = sample()
        doc['elements'] = [t]
        validate_document(doc)
        for bad in ({'table_cols': []}, {'table_rows': [5]}, {'table_cells': [['x']]}, {'font_size': 99}):
            broken = dict(t, **bad)
            doc['elements'] = [broken]
            with self.assertRaises(ValueError):
                validate_document(doc)

    def test_no_ports_and_exports(self):
        t = sample()
        self.assertEqual(core.port_positions(t), [])
        project = core.new_project('T')
        project['sheets'][0]['elements'] = [t]
        with tempfile.TemporaryDirectory() as tmp:
            save_project(project, Path(tmp) / 't.ework')
            self.assertEqual(load_project(Path(tmp) / 't.ework')['sheets'][0]['elements'][0], t)
            core.export_svg(project['sheets'][0], Path(tmp) / 't.svg')
            svg = (Path(tmp) / 't.svg').read_text(encoding='utf-8')
            self.assertIn('MANGUERA BOTONERA', svg)
            self.assertIn('paro+', svg)
            export_project_pdf(project, Path(tmp) / 't.pdf')
            raw = (Path(tmp) / 't.pdf').read_bytes()
            text = raw + b''.join(zlib.decompress(m) for m in
                                  re.findall(rb'stream\r?\n(.*?)\r?\nendstream', raw, re.S) if m[:1] == b'x')
            self.assertIn(b'DESCRIPCION', text)
            self.assertIn(b'marcha', text)


class TableOptions(unittest.TestCase):
    def test_alignment_and_framed_title(self):
        t = sample()
        t['table_col_align'] = ['left', 'right']
        t['table_title_align'] = 'left'
        t['table_title_frame'] = True
        core.check_table(t)
        shapes = core.table_shapes(t)
        texts = {s[3]: s for s in shapes if s[0] in ('text', 'textcenter', 'textend')}
        self.assertEqual(texts['1'][0:2], ('text', 200 + core.TABLE_PAD))
        self.assertEqual(texts['24v'][0:2], ('textend', 500 - core.TABLE_PAD))
        self.assertEqual(texts['MANGUERA BOTONERA'][0], 'text')
        box = core.table_title_box(t)
        self.assertIn(('line', box[0], box[1], box[2], box[1]), shapes, 'recuadro del título')
        resize_table(t, 3, 3)
        self.assertEqual(t['table_col_align'], ['left', 'right', 'right'])

    def test_header_and_title_own_size_and_align(self):
        t = sample()
        t['table_col_align'] = ['left', 'left']
        old = core.table_shapes(t)
        title_old = next(s for s in old if s[3] == 'MANGUERA BOTONERA')
        self.assertEqual(title_old[4], 16, 'tablas antiguas: título = letra + 4')
        t.update(table_header_align='center', table_header_size=18, table_title_size=24)
        core.check_table(t)
        shapes = core.table_shapes(t)
        head = next(s for s in shapes if s[3] == 'NUMERO DE CABLE')
        self.assertEqual((head[0], head[4]), ('textcenter', 18))
        cell = next(s for s in shapes if s[3] == '1')
        self.assertEqual((cell[0], cell[4]), ('text', 12), 'las celdas siguen su columna y su letra')
        title = next(s for s in shapes if s[3] == 'MANGUERA BOTONERA')
        self.assertEqual(title[4], 24)
        box = core.table_title_box(t)
        self.assertEqual(box[3] - box[1], 48, 'el recuadro del título crece con su letra')

    def test_invalid_options_rejected(self):
        for bad in ({'table_title_align': 'diagonal'}, {'table_title_frame': 'si'},
                    {'table_col_align': ['left']}, {'table_header_align': 'x'},
                    {'table_header_size': 3}, {'table_title_size': 12.5}):
            t = dict(sample(), **bad)
            with self.assertRaises(ValueError):
                core.check_table(t)


class TableGui(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f'Tkinter sin pantalla: {exc}')
        self.root.geometry('1400x900')
        from electrical_work import ElectricalWorkApp
        self.app = ElectricalWorkApp(self.root)
        self.root.update()

    def tearDown(self):
        if hasattr(self, 'root'):
            self.root.destroy()

    def _w(self, x, y):
        cv = self.app.canvas
        px, py = self.app._xy(x, y)
        return round(px - cv.canvasx(0)), round(py - cv.canvasy(0))

    def test_place_with_tool(self):
        data = {'title': 'T', 'cols': [100, 200], 'rows': [30, 40], 'cells': [['a', 'b'], ['c', 'd']], 'font_size': 11}
        self.app._table_dialog = lambda item=None, focus=None: data
        self.app._set_tool('table')
        wx, wy = self._w(300, 300)
        self.app.canvas.event_generate('<ButtonPress-1>', x=wx, y=wy, time=tick())
        self.app.canvas.event_generate('<ButtonRelease-1>', x=wx, y=wy, time=tick())
        self.root.update()
        t = self.app.doc['elements'][-1]
        self.assertEqual((t['kind'], t['x'], t['y']), ('table', 300, 300))
        self.assertEqual(t['table_cols'], [100, 200])
        self.assertEqual(self.app.tool, 'select')
        self.assertIsNone(self.app.selected, 'tras aceptar la tabla queda sin seleccionar')
        self.app.undo()
        self.assertFalse(any(e['kind'] == 'table' for e in self.app.doc['elements']))

    def test_drag_column_and_row_borders(self):
        t = sample()
        self.app.doc['elements'] = [t]
        self.app.selected = ('element', t['id'])
        self.app.redraw()
        self.root.update()
        cv = self.app.canvas
        # Borde derecho de la primera columna (x=350) -> 400.
        x0, y0 = self._w(350, 245)
        x1, _ = self._w(400, 245)
        cv.event_generate('<ButtonPress-1>', x=x0, y=y0, time=tick())
        cv.event_generate('<B1-Motion>', x=x1, y=y0, time=tick())
        cv.event_generate('<ButtonRelease-1>', x=x1, y=y0, time=tick())
        self.root.update()
        self.assertEqual(t['table_cols'][0], 200)
        self.assertEqual((t['x'], t['y']), (200, 200), 'la tabla no se mueve')
        # Borde inferior de la segunda fila de celdas (y=290) -> 310.
        bx, by = self._w(300, 290)
        _, by2 = self._w(300, 310)
        cv.event_generate('<ButtonPress-1>', x=bx, y=by, time=tick())
        cv.event_generate('<B1-Motion>', x=bx, y=by2, time=tick())
        cv.event_generate('<ButtonRelease-1>', x=bx, y=by2, time=tick())
        self.root.update()
        self.assertEqual(t['table_rows'][1], 50)
        # Borde inferior de la cabecera (y=230) -> 240.
        hx, hy = self._w(300, 230)
        _, hy2 = self._w(300, 240)
        cv.event_generate('<ButtonPress-1>', x=hx, y=hy, time=tick())
        cv.event_generate('<B1-Motion>', x=hx, y=hy2, time=tick())
        cv.event_generate('<ButtonRelease-1>', x=hx, y=hy2, time=tick())
        self.root.update()
        self.assertEqual(t['table_header_height'], 40)
        self.app.undo()
        self.app.undo()
        self.assertEqual(self.app.doc['elements'][0]['table_rows'][1], 30)

    def _click(self, x, y):
        wx, wy = self._w(x, y)
        cv = self.app.canvas
        cv.event_generate('<Motion>', x=wx, y=wy)
        cv.event_generate('<ButtonPress-1>', x=wx, y=wy, time=tick())
        cv.event_generate('<ButtonRelease-1>', x=wx, y=wy, time=tick())
        self.root.update()

    def test_deselect_with_escape_and_near_clicks(self):
        t = sample()
        self.app.doc['elements'] = [t]
        for point in ((520, 250), (330, 150), (180, 245)):   # fuera del contorno real
            self.app.selected = ('element', t['id'])
            self.app.redraw()
            self.root.update()
            self._click(*point)
            self.assertIsNone(self.app.selected, f'clic en {point} fuera de la tabla deselecciona')
        self._click(300, 245)                                   # dentro: selecciona
        self.assertEqual(self.app.selected, ('element', t['id']))
        self.root.event_generate('<Escape>')
        self.root.update()
        self.assertIsNone(self.app.selected, 'Esc quita la selección')

    def test_double_click_opens_editor_on_clicked_cell(self):
        t = sample()
        self.app.doc['elements'] = [t]
        self.app.redraw()
        self.root.update()
        seen = {}

        def fake(item=None, focus=None):
            seen['focus'] = focus
            data = {'title': item['label'], 'cols': item['table_cols'], 'rows': item['table_rows'],
                    'cells': [r[:] for r in item['table_cells']], 'font_size': 12}
            data['cells'][1][1] = 'paro-'
            return data
        self.app._table_dialog = fake
        wx, wy = self._w(420, 275)
        cv = self.app.canvas
        t0 = tick()
        for dt in (0, 1, 120, 121):   # dos clics seguidos = doble clic real
            kind = '<ButtonPress-1>' if dt in (0, 120) else '<ButtonRelease-1>'
            cv.event_generate(kind, x=wx, y=wy, time=t0 + dt)
        self.root.update()
        self.assertEqual(seen['focus'], (1, 1))
        self.assertEqual(t['table_cells'][1][1], 'paro-')
        self.assertIsNone(self.app.selected, 'tras editar queda sin seleccionar')


class TableEditorGui(unittest.TestCase):
    """Editor real: selección de rango arrastrando y botón Negrita."""

    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f'Tkinter sin pantalla: {exc}')
        self.root.geometry('1400x900')
        from electrical_work import ElectricalWorkApp
        self.app = ElectricalWorkApp(self.root)
        self.root.update()

    def tearDown(self):
        if hasattr(self, 'root'):
            self.root.destroy()

    def _walk(self, w):
        for c in w.winfo_children():
            yield c
            yield from self._walk(c)

    def _open(self, item, step):
        done = {}

        def run():
            top = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
            try:
                step(top, list(self._walk(top)))
                done['ok'] = True
            finally:
                # Nunca dejar el diálogo abierto (bloquearía la prueba).
                if top.winfo_exists():
                    next(w for w in self._walk(top) if isinstance(w, tk.Button) and w.cget('text') == 'Aceptar').invoke()
        self.root.after(200, run)
        data = self.app._table_dialog(item)
        self.assertTrue(done.get('ok'), 'el paso de la prueba se completó')
        return data

    def test_bold_only_selected_word(self):
        t = sample()
        t['table_cells'][0][1] = 'Esto es una prueba'

        def step(top, widgets):
            fields = [w for w in widgets if isinstance(w, tk.Text)]
            # 0: título, 1-2: cabecera, 3..: celdas por filas.
            cell = fields[3 + 1]
            self.assertEqual(cell.get('1.0', 'end-1c'), 'Esto es una prueba')
            cell.focus_force(); top.update()
            cell.tag_add('sel', '1.12', '1.18')            # «prueba»
            next(w for w in widgets if isinstance(w, tk.Button) and w.cget('text') == 'Negrita').invoke()
            self.assertEqual(cell.tag_ranges('b')[0].string if hasattr(cell.tag_ranges('b')[0], 'string')
                             else str(cell.tag_ranges('b')[0]), '1.12')
        data = self._open(t, step)
        self.assertEqual(data['spans'].get('0,1'), [[12, 18]])
        self.app._apply_table_data(t, data)
        core.check_table(t)
        self.assertEqual(t['table_spans'], {'0,1': [[12, 18]]})
        rich = [s for s in core.table_shapes(t) if s[0] == 'rtext']
        self.assertEqual(rich[0][3], (('Esto es una ', False), ('prueba', True)))

    def test_range_of_cells_whole_bold_and_hide_title(self):
        t = sample()

        def step(top, widgets):
            fields = [w for w in widgets if isinstance(w, tk.Text)]
            head0, cell11 = fields[1], fields[3 + 3]
            top.update()
            head0.event_generate('<ButtonPress-1>', x=3, y=3)
            head0.event_generate('<B1-Motion>', x=cell11.winfo_rootx() - head0.winfo_rootx() + 5,
                                 y=cell11.winfo_rooty() - head0.winfo_rooty() + 5, warp=True)
            top.update()
            head0.tag_remove('sel', '1.0', 'end')
            top.focus_set(); top.update()
            next(w for w in widgets if isinstance(w, tk.Button) and w.cget('text') == 'Negrita').invoke()
            next(w for w in widgets if isinstance(w, tk.Checkbutton) and w.cget('text') == 'Mostrar título').invoke()
        data = self._open(t, step)
        self.assertEqual(data['spans'].get('h,0'), [[0, len('NUMERO DE CABLE')]])
        self.assertEqual(data['spans'].get('1,1'), [[0, len('paro+')]])
        self.assertNotIn('2,0', data['spans'])
        self.assertFalse(data['show_title'])

    def test_header_options_centered_dialog_and_no_ctrl_b(self):
        t = sample()

        def step(top, widgets):
            top.update()
            sw, sh = top.winfo_screenwidth(), top.winfo_screenheight()
            cx = top.winfo_rootx() + top.winfo_width() / 2
            cy = top.winfo_rooty() + top.winfo_height() / 2
            self.assertLess(abs(cx - sw / 2), 60, 'centrado horizontal')
            self.assertLess(abs(cy - sh / 2), 80, 'centrado vertical')
            labels = [w.cget('text') for w in widgets if isinstance(w, tk.Label)]
            self.assertFalse(any('Ctrl' in x for x in labels), 'sin texto explicativo')
            self.assertEqual(top.bind_all('<Control-b>'), '', 'sin atajo Ctrl+B')
            combos = [w for w in widgets if isinstance(w, ttk.Combobox)]
            combos[1].set('Derecha')                    # alineación de la cabecera
            spins = [w for w in widgets if isinstance(w, tk.Spinbox)]
            spins[0].delete(0, 'end'); spins[0].insert(0, '22')   # tamaño del título
            spins[1].delete(0, 'end'); spins[1].insert(0, '14')   # tamaño de la cabecera
        data = self._open(t, step)
        self.assertEqual((data['header_align'], data['header_size'], data['title_size']), ('right', 14, 22))
        self.app._apply_table_data(t, data)
        core.check_table(t)
        head = next(s for s in core.table_shapes(t) if s[3] == 'NUMERO DE CABLE')
        self.assertEqual((head[0], head[4]), ('textend', 14))


if __name__ == '__main__':
    unittest.main()
