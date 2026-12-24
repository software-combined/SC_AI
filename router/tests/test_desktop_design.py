"""Keep desktop layout, colours and evidence consistent across platforms."""
import ast
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import Mock, patch

from tests.test_native_setup import module

ROOT = Path(__file__).resolve().parents[2]
PACKAGING = ROOT / 'router/packaging'


def luminance(value):
    channels = [int(value[i:i+2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]
    return red * .2126 + green * .7152 + blue * .0722


class DesignTests(unittest.TestCase):
    def test_mesh_reuses_lines_and_reveals_code_near_pointer(self):
        mesh = module('desktop_mesh')
        mesh.time = Mock()
        mesh.time.monotonic.return_value = 40
        ui, body = Mock(animate=True, bg='#000000', ink='#f4f1ea'), Mock()
        ui.canvas = canvas = Mock()
        body.winfo_children.return_value = []
        for widget in (body, canvas, ui.root):
            widget.winfo_width.return_value = 860
            widget.winfo_height.return_value = 500
            widget.winfo_rootx.return_value = widget.winfo_rooty.return_value = 0
            widget.winfo_pointerxy.return_value = (700, 300)
        frame = mesh.paint(ui, canvas, body)
        frame()
        canvas.after.assert_not_called()  # A timer could re-enter during a slow Tk update.
        self.assertTrue(body.create_text.called)
        count = body.create_line.call_count
        self.assertGreater(count, 0)
        body.coords.reset_mock()
        frame()
        body.coords.assert_not_called()
        mesh.time.monotonic.return_value += .035
        frame()
        self.assertEqual(count, body.create_line.call_count)
        self.assertTrue(body.coords.called)
        ui.animate = False
        frame = mesh.paint(ui, canvas, body)
        frame()
        body.coords.reset_mock()
        mesh.time.monotonic.return_value += 1
        frame()
        body.coords.assert_not_called()

    def test_desktop_keeps_system_pointer_and_plain_action_labels(self):
        for name in ('layout', 'window', 'theme', 'prompt', 'pages'):
            source = (PACKAGING / f'desktop_{name}.py').read_text(encoding='utf-8')
            self.assertNotIn('hand2', source, name)
            self.assertNotRegex(source, r'(Restart|Stop|Remove|Review change|Set up|Manage key|Create bundle)…')

    def test_mac_dock_gets_large_artwork_while_sidebar_stays_small(self):
        tk = Mock()
        with patch.dict(sys.modules, tkinter=tk):
            desktop = module('desktop_window')
        root = tk.Tk.return_value
        root.winfo_screenwidth.return_value = 1440
        root.winfo_screenheight.return_value = 900
        tk.font.families.return_value = ('Inter', 'Space Grotesk')
        width = int.from_bytes(desktop.dialog.ICON.read_bytes()[16:20], 'big')  # PNG header
        tk.PhotoImage.return_value.subsample.side_effect = lambda step: len(range(0, width, step))
        with patch.object(desktop.theme, 'setup'):
            for system in ('aqua', 'win32', 'x11'):
                with self.subTest(system=system):
                    root.tk.call.return_value = system
                    root.iconphoto.reset_mock()
                    ui = desktop.Window(Mock(), dark=False)
                    self.assertEqual(ui.icon, 36)
                    root.iconphoto.assert_called_once_with(True, 570 if system == 'aqua' else 36)

    def test_linux_text_grows_with_room_for_all_tabs(self):
        with patch.dict(sys.modules, tkinter=Mock()):
            metrics = module('desktop_theme').window_metrics
        self.assertEqual(metrics('x11', 2880, 1800), (1024, 570, 1.25))
        self.assertEqual(metrics('x11', 1366, 768), (1024, 570, 1.25))
        self.assertEqual(metrics('x11', 800, 600), (768, 504, 1))
        for system in ('aqua', 'win32'):
            self.assertEqual(metrics(system, 1920, 1080), (860, 500, 1))

    def test_palette_matches_design_guide_and_preserves_contrast(self):
        guide = (ROOT / 'docs/DESIGN.md').read_text(encoding='utf-8')
        roles = re.findall(r'\| `(\w+)` \| `(#[\da-f]{6})` \| `(#[\da-f]{6})` \|', guide)
        # Load only the theme. A real Tk display is exercised by desktop_visual.
        with patch.dict(sys.modules, tkinter=Mock()):
            theme = module('desktop_theme')
        for dark in (False, True):
            palette = theme.palette(dark)
            self.assertEqual({row[0]: row[1 + dark] for row in roles}, palette)
            for text, surface, minimum in [('ink', 'surface', 4.5), ('muted', 'bg', 4.5), ('muted', 'surface', 4.5),
                                           ('on_primary', 'primary', 4.5), ('accent', 'selected', 4.5),
                                           ('good', 'positive', 4.5), ('ring', 'surface', 3),
                                           ('danger', 'surface', 4.5), ('danger', 'secondary', 4.5)]:
                low, high = sorted(luminance(palette[name]) for name in (text, surface))
                self.assertGreaterEqual((high + .05) / (low + .05), minimum, (dark, text, surface))

    def test_new_desktop_surfaces_reuse_the_theme_and_window(self):
        for path in PACKAGING.glob('desktop_*.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if re.fullmatch(r'#[a-fA-F0-9]{3,8}', node.value):
                        self.assertEqual(path.name, 'desktop_theme.py', (path.name, node.lineno))
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    if node.func.attr in ('Tk', 'Toplevel'):
                        self.assertEqual(path.name, 'desktop_window.py', (path.name, node.lineno))

    def test_visual_workflow_runs_native_previews_and_retains_evidence_on_failure(self):
        workflow = (ROOT / '.github/workflows/desktop-visual.yml').read_text(encoding='utf-8')
        for runner, target in [('windows-2025', 'windows/x86_64'), ('macos-15', 'darwin/arm64'),
                               ('ubuntu-24.04', 'linux/x86_64')]:
            self.assertIn('runner: ' + runner + ', target: ' + target, workflow)
        self.assertIn('tests.test_desktop_design', workflow)
        self.assertIn('tools/desktop_visual_runtime.py "${{ matrix.target }}" visual-results --dialogs', workflow)
        self.assertIn('if: always()', workflow)
        self.assertIn('path: router/visual-results/', workflow)
        self.assertIn('contents: read', workflow)
        self.assertNotIn('contents: write', workflow)
