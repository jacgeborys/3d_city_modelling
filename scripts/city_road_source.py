"""QGIS Python adapter. Emit ground-level BDOT carriageways for city_review."""
import json
import os
from pathlib import Path
import sys


def main():
    # Scope the Windows DLL search to this process. Leave PATH untouched.
    if os.name == 'nt':
        dlls = os.add_dll_directory(str(Path(sys.executable).parents[2]/'bin'))
    from osgeo import ogr
    directory = Path(os.environ.get('WARSAW_BDOT', 'D:/QGIS/bdot_basemap/Warszawa'))
    path, = directory.glob('*__OT_SKJZ_L.gpkg')
    source = ogr.Open(str(path), 0)
    layer = source.GetLayerByName('OT_SKJZ_L')
    if layer.GetSpatialRef().GetAuthorityCode(None) != '2180':
        raise ValueError('Expected BDOT centre lines in EPSG:2180')
    layer.SetAttributeFilter("POLOZENIE='na powierzchni gruntu' AND KATEGORIAISTNIENIA='eksploatowany'")
    layer.SetSpatialFilterRect(630609,480705,644609,494705)
    for row in layer:
        geometry = row.GetGeometryRef()
        if not geometry:
            continue
        parts = geometry if geometry.GetGeometryName()=='MULTILINESTRING' else [geometry]
        for line in parts:
            pts = [(round(x-636409,2),round(y-487105,2)) for x,y,*_ in line.GetPoints()]
            if len(pts)>1:
                print(json.dumps([row.GetFID(),row['KLASADROGI'],pts]))


if __name__ == '__main__':
    main()
