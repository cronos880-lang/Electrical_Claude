"""Tabla: modelo, editor, arrastre de bordes, PDF/SVG y guardado."""
from __future__ import annotations

import re
import sys
import tempfile
import tkinter as tk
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
    t = make_table(200, 200, rows=3, cols=2, title='MANGUERA BOTONERA')
    t['table_cells'] = [['NUMERO DE CABLE', 'DESCRIPCION'], ['1', '24v'], ['2', 'paro+']]
    return t


class TableModel(unittest.TestCase):
    def test_bounds_and_resize_keep_text(self):
        t = sample()
        self.assertEqual(table_bounds(t), ([200, 350, 500], [200, 230, 260, 290]))
        resize_table(t, 4, 3)
        self.assertEqual(len(t['table_rows']), 4)
        self.assertEqual(t['table_cells'][1], ['1', '24v', ''])
        resize_table(t, 2, 1)
        self.assertEqual(t['table_cells'], [['NUMERO DE CABLE'], ['1']])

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

    def test_invalid_options_rejected(self):
        for bad in ({'table_title_align': 'diagonal'}, {'table_title_frame': 'si'},
                    {'table_col_align': ['left']}):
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
        # Borde inferior de la segunda fila (y=260) -> 280.
        bx, by = self._w(300, 260)
        _, by2 = self._w(300, 280)
        cv.event_generate('<ButtonPress-1>', x=bx, y=by, time=tick())
        cv.event_generate('<B1-Motion>', x=bx, y=by2, time=tick())
        cv.event_generate('<ButtonRelease-1>', x=bx, y=by2, time=tick())
        self.root.update()
        self.assertEqual(t['table_rows'][1], 50)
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
            data['cells'][2][1] = 'paro-'
            return data
        self.app._table_dialog = fake
        wx, wy = self._w(420, 275)
        cv = self.app.canvas
        t0 = tick()
        for dt in (0, 1, 120, 121):   # dos clics seguidos = doble clic real
            kind = '<ButtonPress-1>' if dt in (0, 120) else '<ButtonRelease-1>'
            cv.event_generate(kind, x=wx, y=wy, time=t0 + dt)
        self.root.update()
        self.assertEqual(seen['focus'], (2, 1))
        self.assertEqual(t['table_cells'][2][1], 'paro-')
        self.assertIsNone(self.app.selected, 'tras editar queda sin seleccionar')


if __name__ == '__main__':
    unittest.main()
