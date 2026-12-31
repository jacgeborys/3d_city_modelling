"""Small workflow tests without Blender or project data."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import city_render
import city_review
import city_views


class Workflow(unittest.TestCase):
    def test_existing_shots(self):
        for key in ('west','south','centre','gdanski_east','obozowa','paryska'):
            pos,aim,lens = city_views.SHOTS[key]
            self.assertNotEqual(pos,aim)
            self.assertGreater(lens,0)
        self.assertEqual(city_render.MASTER.name,'Warsaw_city.blend')

    def test_invalid_frame(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'frame.png'
            for size in [(100,100),(1920,1080)]:
                Image.new('RGB',size).save(path)
                with self.assertRaises(ValueError):
                    city_render.validate(path)

    def test_atomic_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root/'Warsaw_obozowa.png'
            output.write_bytes(b'previous image')

            def guard(stage,view,scene,args):
                Path(args[-1]).touch()

            def finish(cmd,**kwargs):
                image = Image.new('RGB',(1920,1080))
                ImageDraw.Draw(image).rectangle((0,0,960,1080),fill='white')
                image.save(cmd[-1])

            with patch.multiple(city_render,OUTPUT=root,RENDERS=root,guarded=guard), \
                    patch.object(city_render.psutil,'process_iter',return_value=[]):
                with patch.object(city_render.subprocess,'run',side_effect=OSError):
                    with self.assertRaises(OSError):
                        city_render.render('obozowa')
                self.assertEqual(output.read_bytes(),b'previous image')
                with patch.object(city_render.subprocess,'run',side_effect=finish):
                    city_render.render('obozowa')
                city_render.validate(output)
                self.assertEqual(list(root.iterdir()),[output])

    def test_camera_excludes_points_behind_eye(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'Warsaw_test.png').touch()
            with patch.multiple(city_review,RENDERS=root,SHOTS={'test':((0,0,0),(0,10,0),36)}):
                self.assertEqual(city_review.camera(0,-100,0),(0,''))
                self.assertEqual(city_review.camera(0,100,0),(192,'test'))


if __name__=='__main__':
    unittest.main()
