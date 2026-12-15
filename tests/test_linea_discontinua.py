"""Cable discontinuo (tierra / PE): se comporta como un cable a 90°; solo cambia el trazo."""
from __future__ import annotations

import sys
import tempfile
import tkinter as tk
import unittest
import zlib
import re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core  # noqa: E402
from core import (make_dashed_wire, make_wire, junction_points, dash_segments,  # noqa: E402
                  save_project, load_project, validate_document, export_svg)
from pdf_export import export_project_pdf  # noqa: E402

_clock = [1000]


def tick():
    _clock[0] += 1000
    return _clock[0]


class DashedCore(unittest.TestCase):
    def test_pattern(self):
        segs = dash_segments((0, 0), (20, 0))
        self.assertEqual(segs, [((0.0, 0.0), (6.0, 0.0)), ((10.0, 0.0), (16.0, 0.0)), ((20.0, 0.0), (20.0, 0.0))][:len(segs)])
        self.assertEqual(segs[0], ((0.0, 0.0), (6.0, 0.0)))
        self.assertEqual(segs[1], ((10.0, 0.0), (16.0, 0.0)))

    def test_saved_as_straight_line_with_style(self):
        project = core.new_project('Discontinua')
        doc = project['sheets'][0]
        doc['wires'] = [make_dashed_wire((100, 100), (300, 220))]
        with tempfile.TemporaryDirectory() as tmp:
            save_project(project, Path(tmp) / 'd.ework')
            loaded = load_project(Path(tmp) / 'd.ework')
            w = loaded['sheets'][0]['wires'][0]
            self.assertNotIn(w.get('mode'), ('straight', 'rectangle'))
            self.assertEqual(w['line_style'], 'dashed')
            svg = Path(tmp) / 'd.svg'
            export_svg(loaded['sheets'][0], svg)
            self.assertIn('stroke-dasharray="6 4"', svg.read_text(encoding='utf-8'))
            pdf = Path(tmp) / 'd.pdf'
            export_project_pdf(loaded, pdf)
            raw = pdf.read_bytes()
            streams = b''.join(zlib.decompress(m) for m in re.findall(rb'stream\r?\n(.*?)\r?\nendstream', raw, re.S)
                               if m[:1] == b'x')
            self.assertIn(b'[6 4] 0 d', streams + raw)

    def test_invalid_style_rejected(self):
        doc = core.new_document()
        w = make_dashed_wire((100, 100), (300, 100))
        w['line_style'] = 'zigzag'
        doc['wires'] = [w]
        with self.assertRaises(ValueError):
            validate_document(doc)

    def test_is_a_conductor_with_junction(self):
        doc = core.new_document()
        doc['wires'] = [make_wire((100, 200), (400, 200)),
                        make_dashed_wire((250, 200), (250, 400))]
        self.assertEqual(junction_points(doc), [(250, 200)])

    def test_orthogonal_elbow(self):
        w = make_dashed_wire((100, 100), (300, 250))
        self.assertEqual(w['points'], [[100, 100], [300, 100], [300, 250]])
        w = make_dashed_wire((100, 100), (300, 250), horizontal_first=False)
        self.assertEqual(w['points'], [[100, 100], [100, 250], [300, 250]])

    def test_follows_component_like_a_cable(self):
        doc = core.new_document()
        el = core.make_symbol('contact_no', 300, 300, 'S1', draw_scale=doc['drawing_scale'])
        top = core.port_positions(el)[0]
        w = make_dashed_wire((100, 100), top)
        doc['elements'] = [el]
        doc['wires'] = [w]
        core.move_element(doc, el['id'], 400, 300)
        new_top = core.port_positions(el)[0]
        self.assertEqual(tuple(w['points'][-1]), tuple(new_top))
        self.assertEqual(w['line_style'], 'dashed')
        validate_document(doc)


class DashedGui(unittest.TestCase):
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

    def _click(self, x, y):
        cv = self.app.canvas
        px, py = self.app._xy(x, y)
        wx, wy = round(px - cv.canvasx(0)), round(py - cv.canvasy(0))
        cv.event_generate('<Motion>', x=wx, y=wy)
        cv.event_generate('<ButtonPress-1>', x=wx, y=wy, time=tick())
        cv.event_generate('<ButtonRelease-1>', x=wx, y=wy, time=tick())
        self.root.update()

    def test_tool_in_lines_group_and_draws(self):
        self.assertIn('wire_dashed', self.app._groups['wire_group'])
        self.app._set_tool('wire_dashed')
        self._click(200, 300)
        self._click(500, 450)
        wire = self.app.doc['wires'][-1]
        self.assertEqual(wire['line_style'], 'dashed')
        self.assertEqual(wire['points'], [[200, 300], [500, 300], [500, 450]])
        self.assertTrue(self.app.canvas.find_withtag(f'wire:{wire["id"]}'))

    def test_select_by_clicking_in_a_gap(self):
        wire = make_dashed_wire((200, 300), (600, 300))
        self.app.doc['wires'] = [wire]
        self.app.redraw()
        self.app._set_tool('select')
        self._click(208, 300)  # 8 unidades: en un hueco del patrón 6-4
        self.assertEqual(self.app.selected, ('wire', wire['id']))


if __name__ == '__main__':
    unittest.main()
