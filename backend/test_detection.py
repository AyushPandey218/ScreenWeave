"""Regressions for small controls, pill buttons, input fallback and schema-safe output."""
import io
import unittest
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.layout import Layout
from app.main import app
from app.media import image_source
from reconstruct import reconstruct


def run(image, found):
    stream = io.BytesIO()
    image.save(stream, format='PNG')
    with patch('reconstruct.RapidOCR') as engine:
        engine.return_value.return_value = (found, None)
        return reconstruct(stream.getvalue())


class DetectionTests(unittest.TestCase):
    def test_small_labelled_button_stays_editable(self):
        image = Image.new('RGB', (300, 120), 'white')
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((100, 40, 190, 76), radius=8, fill='#1d4ed8')
        result = run(image, [([[118, 50], [172, 50], [172, 66], [118, 66]], 'Sign in', .98)])
        buttons = [e for e in result['elements'] if e['type'] == 'button']
        self.assertEqual(len(buttons), 1)
        self.assertEqual(buttons[0]['text'], 'Sign in')
        self.assertNotIn('src', buttons[0])

    def test_tight_pill_button_is_not_dropped(self):
        image = Image.new('RGB', (300, 120), 'white')
        ImageDraw.Draw(image).rounded_rectangle((100, 44, 170, 74), radius=15, fill='#0f766e')
        result = run(image, [([[106, 48], [164, 48], [164, 70], [106, 70]], 'Buy now', .97)])
        self.assertEqual([e['type'] for e in result['elements']], ['button'])

    def test_unlabelled_small_box_is_not_an_input(self):
        image = Image.new('RGB', (300, 160), 'white')
        ImageDraw.Draw(image).rounded_rectangle((40, 40, 120, 100), radius=6, fill='#fde68a')
        result = run(image, [])
        self.assertEqual([e['type'] for e in result['elements']], ['container'])

    def test_output_is_schema_valid_and_has_confidence(self):
        image = Image.new('RGB', (200, 100), 'white')
        ImageDraw.Draw(image).text((2, 2), 'Edge', fill='black')
        # OCR boxes can poke outside the image or collapse to zero width.
        result = run(image, [([[-3, -2], [40, -2], [40, 14], [-3, 14]], 'Edge', .9),
                             ([[150, 50], [150.4, 50], [150.4, 60], [150, 60]], 'i', .5)])
        Layout.model_validate(result)
        self.assertTrue(all('confidence' in e for e in result['elements']))

    def test_large_image_source_keeps_size(self):
        noise = np.random.default_rng(1).integers(0, 255, (600, 900, 3), dtype=np.uint8)
        src = image_source(noise, limit=1_500_000)
        self.assertTrue(src.startswith('data:image/jpeg;base64,'))
        decoded = Image.open(io.BytesIO(__import__('base64').b64decode(src.split(',')[1])))
        self.assertEqual(decoded.size, (900, 600))

    def test_preview_render_skips_exports(self):
        layout = {'version': 1, 'viewport': {'width': 100, 'height': 50}, 'background': '#ffffff',
                  'elements': [{'id': 'a', 'type': 'text', 'x': 0, 'y': 0, 'width': 50, 'height': 20, 'text': 'Hi'}]}
        response = TestClient(app).post('/render?exports=false', json=layout)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['exports'], {})
        self.assertIn('Hi', response.json()['html'])


if __name__ == '__main__':
    unittest.main()
