"""Anexo fotográfico: fotos dentro del proyecto e impresas al final del PDF."""
from __future__ import annotations

import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core  # noqa: E402
from pdf_export import export_project_pdf  # noqa: E402

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


def make_jpg(folder, name, size, exif_rotate=False):
    path = Path(folder) / name
    im = Image.new('RGB', size, '#3a7')
    if exif_rotate:
        exif = Image.Exif()
        exif[0x0112] = 6        # orientación: girar 90°
        im.save(path, exif=exif)
    else:
        im.save(path)
    return path


@unittest.skipUnless(Image, 'Pillow no disponible')
class PhotosCore(unittest.TestCase):
    def test_reduce_orient_and_validate(self):
        with tempfile.TemporaryDirectory() as tmp:
            big = core.make_photo(make_jpg(tmp, 'a.jpg', (4000, 3000)), 'Cuadro')
            self.assertEqual((big['width'], big['height']), (1800, 1350))
            rot = core.make_photo(make_jpg(tmp, 'b.jpg', (800, 400), exif_rotate=True))
            self.assertEqual((rot['width'], rot['height']), (400, 800), 'respeta la orientación EXIF')
            for bad in ({'caption': 'x\ny'}, {'format': 'gif'}, {'width': 0}, {'data': ''}):
                with self.assertRaises(ValueError):
                    core.check_photo(dict(big, **bad))

    def test_saved_in_project_and_pdf_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = core.new_project('Fotos')
            project['photos'] = [core.make_photo(make_jpg(tmp, f'{i}.jpg', (1200, 900)), f'Foto {i}')
                                 for i in range(3)]
            core.save_project(project, Path(tmp) / 'p.ework')
            loaded = core.load_project(Path(tmp) / 'p.ework')
            self.assertEqual([p['caption'] for p in loaded['photos']], ['Foto 0', 'Foto 1', 'Foto 2'])
            self.assertEqual(export_project_pdf(loaded, Path(tmp) / 'a.pdf', include_photos=True), 4)
            self.assertEqual(export_project_pdf(loaded, Path(tmp) / 'b.pdf', photos_only=True), 3)
            self.assertEqual(export_project_pdf(loaded, Path(tmp) / 'c.pdf'), 1, 'sin fotos si no se piden')
            raw = (Path(tmp) / 'b.pdf').read_bytes()
            self.assertEqual(raw.count(b'/Subtype /Image'), 3)

    def test_project_without_photos_still_valid(self):
        project = core.new_project('Sin fotos')
        core.validate_project(project)
        project['photos'] = [{'id': 'x'}]
        with self.assertRaises(ValueError):
            core.validate_project(project)


@unittest.skipUnless(Image, 'Pillow no disponible')
class PhotosGui(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f'Tkinter sin pantalla: {exc}')
        self.root.geometry('1400x900')
        from electrical_work import ElectricalWorkApp
        self.app = ElectricalWorkApp(self.root)
        self.root.update()
        self.tmp = tempfile.TemporaryDirectory()
        self.files = [str(make_jpg(self.tmp.name, f'cuadro_{i}.jpg', (900, 600))) for i in range(3)]

    def tearDown(self):
        self.tmp.cleanup()
        if hasattr(self, 'root'):
            self.root.destroy()

    def _walk(self, w):
        for c in w.winfo_children():
            yield c
            yield from self._walk(c)

    def _run_dialog(self, actions):
        import electrical_work
        orig = electrical_work.filedialog.askopenfilenames
        electrical_work.filedialog.askopenfilenames = lambda **kw: tuple(self.files)

        def step():
            top = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
            widgets = list(self._walk(top))
            button = lambda text: next(w for w in widgets if isinstance(w, tk.Button) and w.cget('text') == text)
            tree = next(w for w in widgets if w.winfo_class() == 'Treeview')
            entry = next(w for w in widgets if isinstance(w, tk.Entry))
            actions(button, tree, entry)
        try:
            self.root.after(150, step)
            return self.app._photos_dialog()
        finally:
            electrical_work.filedialog.askopenfilenames = orig

    def test_add_caption_reorder_remove_accept(self):
        def actions(button, tree, entry):
            button('Añadir fotos…').invoke()
            self.assertEqual(len(tree.get_children()), 3)
            tree.selection_set(tree.get_children()[2]); self.root.update()
            entry.delete(0, 'end'); entry.insert(0, 'Máquina vista frontal'); self.root.update()
            button('↑ Subir').invoke()
            tree.selection_set(tree.get_children()[0]); self.root.update()
            button('Quitar').invoke()
            button('Aceptar').invoke()
        self.assertTrue(self._run_dialog(actions))
        captions = [p['caption'] for p in self.app.project['photos']]
        self.assertEqual(captions, ['Máquina vista frontal', 'cuadro_1'])
        self.assertTrue(self.app.dirty)

    def test_cancel_discards(self):
        def actions(button, tree, entry):
            button('Añadir fotos…').invoke()
            button('Cancelar').invoke()
        self.assertFalse(self._run_dialog(actions))
        self.assertNotIn('photos', self.app.project)


if __name__ == '__main__':
    unittest.main()
