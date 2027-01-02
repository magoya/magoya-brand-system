"""Contract for the two localized resource guides; no network or dependencies."""
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUIDES = {'es': ('como-lo-hago/index.html', 'Descargar skill'),
          'en': ('en/how-i-do-it/index.html', 'Download skill')}

class GuideParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.styles = []
        self.inline = 0
        self.anchors = []
        self.active = None
        self.lang = None
        self.robots = None
        self.skills_before_cards = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = a.get('class', '').split()
        if tag == 'html': self.lang = a.get('lang')
        if tag == 'meta' and a.get('name') == 'robots': self.robots = a.get('content')
        if tag == 'link' and a.get('rel') == 'stylesheet': self.styles.append(a.get('href'))
        if tag == 'style': self.inline += 1
        if 'skill-resource' in classes: self.skills_before_cards.append('skill')
        if tag == 'a':
            self.active = [a, '']
            self.anchors.append(self.active)
            if 'task-card' in classes: self.skills_before_cards.append('card')

    def handle_endtag(self, tag):
        if tag == 'a': self.active = None

    def handle_data(self, data):
        if self.active is not None: self.active[1] += data

def luminance(color):
    rgb = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
    linear = [c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in rgb]
    return sum(c*w for c,w in zip(linear, (.2126,.7152,.0722)))

class GuideTests(unittest.TestCase):
    def test_localized_structure_accessible_names_and_shared_styles(self):
        for lang, (path, label) in GUIDES.items():
            with self.subTest(lang=lang):
                parser = GuideParser()
                parser.feed((ROOT/path).read_text())
                self.assertEqual(parser.lang, lang)
                self.assertEqual(parser.robots, 'noindex, nofollow')
                self.assertEqual(parser.styles, ['/tokens.css','/nav.css','/como-lo-hago.css'])
                self.assertEqual(parser.inline, 0)
                self.assertEqual(parser.skills_before_cards, ['skill']*3+['card']*5)
                skills = [(a,t) for a,t in parser.anchors if t.strip().startswith(label)]
                self.assertEqual(len(skills), 3)
                names = []
                for a,t in skills:
                    self.assertTrue(a['aria-label'].startswith(label+': '))
                    self.assertGreater(len(a['aria-label']), len(label)+2)
                    self.assertTrue(a['href'].startswith('https://drive.google.com/file/d/'))
                    names.append(a['aria-label'])
                self.assertEqual(len(set(names)), 3)
                self.assertTrue(any(a.get('hreflang') == ('en' if lang=='es' else 'es') for a,t in parser.anchors))

    def test_heading_label_contrast(self):
        css = (ROOT/'como-lo-hago.css').read_text()
        tokens = (ROOT/'tokens.css').read_text()
        selected = re.search(r'\.head \.k\{[^}]*\bcolor:var\((--[\w-]+)\)', css).group(1)
        fg = re.search(re.escape(selected)+r':\s*(#[\da-fA-F]{6})', tokens).group(1)
        bg = re.search(r'--color-canvas-meta:\s*(#[\da-fA-F]{6})', tokens).group(1)
        a,b = sorted((luminance(fg),luminance(bg)))
        self.assertGreaterEqual((b+.05)/(a+.05), 4.5)

if __name__ == '__main__': unittest.main()
