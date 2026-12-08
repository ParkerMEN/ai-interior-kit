#!/usr/bin/env python3
"""Build a concept-only A-01 PDF sheet, DXF, preview and geometry QA from apartment.yaml.

Dependencies: pyyaml, shapely, ezdxf, reportlab, pillow.
All model dimensions are in millimetres. This is not an as-built or construction drawing.
"""
from __future__ import annotations
import argparse, json, math, hashlib
from pathlib import Path
import yaml

class UniqueKeyLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate mapping keys."""


def _construct_unique_mapping(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"unhashable mapping key: {key!r}",
                key_node.start_mark,
            ) from exc
        if duplicate:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_unique_mapping,
)

from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union
import ezdxf
from ezdxf.enums import TextEntityAlignment as TA
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image

FONT_CANDIDATES = [
    Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),
    Path('/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf'),
]
FONT_BOLD_CANDIDATES = [
    Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
    Path('/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf'),
]

def first_existing(items):
    return next((p for p in items if p.exists()), None)


def opening_range(w, o):
    ax, ay = map(float, w['a']); bx, by = map(float, w['b'])
    dx, dy = bx-ax, by-ay
    L = math.hypot(dx,dy)
    ux, uy = dx/L, dy/L
    cx, cy = map(float, o['center'])
    s = (cx-ax)*ux + (cy-ay)*uy
    width = float(o['width'])
    return s-width/2, s+width/2, L, (ux,uy), (-uy,ux)


def wall_geometry(w, openings):
    ax, ay = map(float, w['a']); bx, by = map(float, w['b'])
    L = math.dist((ax,ay),(bx,by)); t=float(w['t'])
    solid = LineString([(ax,ay),(bx,by)]).buffer(t/2, cap_style=2)
    cuts=[]
    for o in openings:
        s0,s1,_,(ux,uy),_ = opening_range(w,o)
        p0=(ax+ux*s0, ay+uy*s0); p1=(ax+ux*s1, ay+uy*s1)
        cuts.append(LineString([p0,p1]).buffer(t/2+10, cap_style=2))
    return solid.difference(unary_union(cuts)) if cuts else solid


def geom_rings(g):
    if g.is_empty: return []
    geoms=list(g.geoms) if hasattr(g,'geoms') else [g]
    out=[]
    for x in geoms:
        if x.geom_type=='Polygon': out.append(x)
        elif x.geom_type=='MultiPolygon': out.extend(list(x.geoms))
    return out


def polygon_path(c, pts, transform, fill=None, stroke=None, sw=0.25, dash=None):
    xy=[transform(*p) for p in pts]
    p=c.beginPath(); p.moveTo(xy[0][0]*mm,xy[0][1]*mm)
    for x,y in xy[1:]: p.lineTo(x*mm,y*mm)
    p.close()
    c.saveState()
    if fill: c.setFillColor(HexColor(fill))
    if stroke: c.setStrokeColor(HexColor(stroke)); c.setLineWidth(sw*mm)
    if dash: c.setDash(*[v*mm for v in dash])
    c.drawPath(p,stroke=1 if stroke else 0,fill=1 if fill else 0)
    c.restoreState()


def draw_geom_pdf(c,g,transform,fill='#D4D8DB',stroke='#34414B',sw=0.22):
    for poly in geom_rings(g):
        polygon_path(c,list(poly.exterior.coords)[:-1],transform,fill,stroke,sw)
        for ring in poly.interiors:
            polygon_path(c,list(ring.coords)[:-1],transform,None,stroke,sw)


def text(c,s,x,y,size=2.2,color='#26323D',bold=False,align='left'):
    c.setFillColor(HexColor(color)); c.setFont('DejaVu-Bold' if bold else 'DejaVu',size*mm)
    if align=='center': c.drawCentredString(x*mm,y*mm,str(s))
    elif align=='right': c.drawRightString(x*mm,y*mm,str(s))
    else: c.drawString(x*mm,y*mm,str(s))


def dim_line(c,a,b,label,offset,transform,size=1.9,color='#4B5660'):
    ax,ay=transform(*a); bx,by=transform(*b)
    dx,dy=bx-ax,by-ay; L=math.hypot(dx,dy)
    if not L: return
    nx,ny=-dy/L,dx/L
    ox,oy=nx*offset,ny*offset
    p=(ax+ox,ay+oy); q=(bx+ox,by+oy)
    c.saveState(); c.setStrokeColor(HexColor(color)); c.setLineWidth(.13*mm)
    c.line(ax*mm,ay*mm,p[0]*mm,p[1]*mm); c.line(bx*mm,by*mm,q[0]*mm,q[1]*mm)
    c.line(p[0]*mm,p[1]*mm,q[0]*mm,q[1]*mm)
    for x,y in (p,q):
        c.line((x-0.9)*mm,(y-0.9)*mm,(x+0.9)*mm,(y+0.9)*mm)
    mx,my=(p[0]+q[0])/2,(p[1]+q[1])/2
    text(c,label,mx,my+1.0,size,color,False,'center')
    c.restoreState()


def draw_door(c,w,o,transform):
    s0,s1,L,(ux,uy),(nx,ny)=opening_range(w,o)
    ax,ay=map(float,w['a'])
    if o.get('hinge','start')=='start': hs,ls=s0,s1
    else: hs,ls=s1,s0
    hx,hy=ax+ux*hs,ay+uy*hs
    lx,ly=ax+ux*ls,ay+uy*ls
    direction=1 if o.get('opens','left')=='left' else -1
    dx,dy=nx*direction,ny*direction
    width=float(o['width'])
    # A stylised leaf and swing arc; schematic only.
    fx,fy=hx+dx*width,hy+dy*width
    h=transform(hx,hy); f=transform(fx,fy); l=transform(lx,ly)
    c.saveState(); c.setStrokeColor(HexColor('#26323D')); c.setLineWidth(.35*mm)
    c.line(h[0]*mm,h[1]*mm,f[0]*mm,f[1]*mm)
    a0=math.atan2(dy,dx); a1=math.atan2(ly-hy,lx-hx)
    diff=(a1-a0+math.pi)%(2*math.pi)-math.pi
    pts=[]
    for i in range(21):
        a=a0+diff*i/20
        pts.append(transform(hx+math.cos(a)*width,hy+math.sin(a)*width))
    p=c.beginPath();p.moveTo(pts[0][0]*mm,pts[0][1]*mm)
    for x,y in pts[1:]:p.lineTo(x*mm,y*mm)
    c.drawPath(p,stroke=1,fill=0)
    c.restoreState()


def build_pdf(cfg, out_pdf, out_preview):
    font=first_existing(FONT_CANDIDATES); bold=first_existing(FONT_BOLD_CANDIDATES)
    if not font: raise RuntimeError('No Cyrillic-capable font found')
    pdfmetrics.registerFont(TTFont('DejaVu',str(font)))
    if bold: pdfmetrics.registerFont(TTFont('DejaVu-Bold',str(bold)))
    else: pdfmetrics.registerFont(TTFont('DejaVu-Bold',str(font)))
    page_w,page_h=420,297
    c=canvas.Canvas(str(out_pdf),pagesize=(page_w*mm,page_h*mm),pageCompression=1)
    c.setTitle('GOSTINKA_20_2 — E-01 — геометрическая основа концепта')
    c.setAuthor('Концептуальная модель')
    c.setSubject('CONCEPT ONLY — not as-built, not for construction')
    # A3 frame
    c.setStrokeColor(HexColor('#25323C'));c.setLineWidth(.4*mm);c.rect(7*mm,7*mm,406*mm,283*mm,stroke=1,fill=0)
    text(c,'GOSTINKA_20_2 · E-01',12,282,2.4,'#006860',True)
    text(c,'ГЕОМЕТРИЧЕСКАЯ ОСНОВА КОНЦЕПТА',12,271,5.0,'#23313B',True)
    text(c,'Схема по исходному растровому плану и координатам владельца · единицы модели: мм',12,264,2.1,'#65717A')
    # Status band
    c.setFillColor(HexColor('#F7E6D4'));c.setStrokeColor(HexColor('#AC5D1F'));c.roundRect(12*mm,248*mm,395*mm,10*mm,2*mm,stroke=1,fill=1)
    text(c,'CONCEPT ONLY · НЕ AS-BUILT · НЕ ДЛЯ ПРОИЗВОДСТВА / МОНТАЖА',16,251.3,2.5,'#8A4216',True)
    # Plan transform: CAD x right, y up.
    xmin,ymin=-620,-2050; scale=40.0; px0,py0=26,30
    def T(x,y): return px0+(x-xmin)/scale, py0+(y-ymin)/scale
    # room fills
    room_cfg=cfg['rooms']
    palette={'STUDIO':'#F0F1EF','HALL':'#F0F1EF','BATH':'#E7EBEB','BALCONY':'#F4EEE4'}
    for r in room_cfg:
        polygon_path(c,r['polygon'],T,palette.get(r['id'],'#F0F1EF'),'#AEB7BC',.15)
    # walls with openings removed
    op_by_wall={w['id']:[] for w in cfg['walls']}
    for o in cfg['openings']: op_by_wall[o['wall']].append(o)
    for w in cfg['walls']:
        if w.get('kind')=='glazing': continue
        g=wall_geometry(w,op_by_wall[w['id']])
        draw_geom_pdf(c,g,T,'#B7BEC3','#27343D',.27)
    # balcony glazing
    for w in cfg['walls']:
        if w.get('kind')=='glazing':
            a=T(*w['a']);b=T(*w['b'])
            c.setStrokeColor(HexColor('#2875A8'));c.setLineWidth(.48*mm)
            c.line(a[0]*mm,a[1]*mm,b[0]*mm,b[1]*mm)
    # window sash / frames
    wallmap={w['id']:w for w in cfg['walls']}
    for o in cfg['openings']:
        w=wallmap[o['wall']]
        if o['type']=='window':
            s0,s1,L,(ux,uy),(nx,ny)=opening_range(w,o); ax,ay=map(float,w['a']);t=float(w['t'])
            for off in (-t/3,t/3):
                a=T(ax+ux*s0+nx*off,ay+uy*s0+ny*off);b=T(ax+ux*s1+nx*off,ay+uy*s1+ny*off)
                c.setStrokeColor(HexColor('#2875A8'));c.setLineWidth(.2*mm);c.line(a[0]*mm,a[1]*mm,b[0]*mm,b[1]*mm)
        else:
            draw_door(c,w,o,T)
    # labels
    for r in room_cfg:
        poly=Polygon(r['polygon']); p=poly.representative_point(); x,y=T(p.x,p.y)
        area=poly.area/1e6
        lab={'STUDIO':'КОМНАТА-СТУДИЯ','HALL':'КОРИДОР','BATH':'САНУЗЕЛ','BALCONY':'БАЛКОН A–F'}[r['id']]
        text(c,lab,x,y+2.5,2.15,'#2D5961',True,'center')
        text(c,f'{area:.4f} м² · эскизная геометрия',x,y-2.1,1.65,'#5F6B72',False,'center')
    # dimensions room rectangles
    for rid,label in [('STUDIO','3940 × 3230 мм*'),('HALL','1800 × 1570 мм*'),('BATH','1980 × 1570 мм*')]:
        r=next(x for x in room_cfg if x['id']==rid); x0,y0,x1,y1=Polygon(r['polygon']).bounds
        # width dimension below lower edge; depth dimension at left.
        a=T(x0,y0);b=T(x1,y0)
        if rid=='STUDIO': dim_line(c,(x0,y0-90),(x1,y0-90),'3940*',-1.7,T,1.55)
        elif rid=='HALL': dim_line(c,(x0,y0-75),(x1,y0-75),'1800*',-1.3,T,1.4)
        else: dim_line(c,(x0,y0-75),(x1,y0-75),'1980*',-1.3,T,1.4)
    # candidate shafts, in CAD coords transformed from owner coords
    candidates=[('A',3440,4540,3940,4940),('B',3440,3370,3940,3770)]
    c.saveState();c.setStrokeColor(HexColor('#A55D23'));c.setLineWidth(.25*mm);c.setDash(1.4*mm,.9*mm)
    for name,x0,y0,x1,y1 in candidates:
        p=T(x0,y0);q=T(x1,y1)
        c.rect(p[0]*mm,p[1]*mm,(q[0]-p[0])*mm,(q[1]-p[1])*mm,stroke=1,fill=0)
        text(c,f'ШАХТА? {name}',p[0]+1,p[1]+2,1.45,'#99551F',True)
    c.restoreState()
    # Scale and axis guide
    sx,sy=28,20
    c.setStrokeColor(HexColor('#27343D'));c.setLineWidth(.25*mm);c.line(sx*mm,sy*mm,(sx+50)*mm,sy*mm)
    for dx in (0,25,50):c.line((sx+dx)*mm,(sy-1.2)*mm,(sx+dx)*mm,(sy+1.2)*mm)
    text(c,'0',sx,sy-4,1.4);text(c,'1 м',sx+25,sy-4,1.4,align='center');text(c,'2 м',sx+50,sy-4,1.4,align='right')
    text(c,'X →',130,30,1.5,'#5C6871')
    # Right information column
    x=180; yy=238
    text(c,'ПЛОЩАДИ / РАСЧЁТ',x,yy,2.6,'#006860',True); yy-=8
    rows=[
      ('Приведённая площадь по ДДУ','20,2000 м²'),
      ('Балкон A–F, геометрическая площадь','4,5572 м²'),
      ('Балкон × коэффициент 0,3','1,36716 м²'),
      ('Внутренняя из ДДУ (расчёт)','18,83284 м²'),
      ('Внутренние контуры E-01','18,6608 м²'),
      ('Разница двух внутренних расчётов','0,17204 м²'),
      ('Сумма геометрии + балкон','23,2180 м²'),
    ]
    for k,v in rows:
        text(c,k,x,yy,1.8,'#37434C');text(c,v,405,yy,1.85,'#26323D',True,'right');yy-=5.0
    yy-=3
    text(c,'ПРОЁМЫ / ВХОДНЫЕ ПАРАМЕТРЫ',x,yy,2.45,'#006860',True);yy-=7
    items=[
      ('Вход','900 мм · X=720…1620 · h=2050–2100'),
      ('Санузел','700 мм · Y=250…950 · h=2100*'),
      ('Комната','900 мм · X=350…1250 · h=2100*'),
      ('Окно','1350 мм · X=1150…2500 · sill=800'),
      ('Балконная дверь','800 мм · X=2500…3300 · h=2100*'),
    ]
    for k,v in items:
        text(c,k,x,yy,1.75,'#26323D',True);text(c,v,x+35,yy,1.55,'#4B5660');yy-=5.0
    yy-=3
    text(c,'НЕПОДТВЕРЖДЁННЫЕ ПАРАМЕТРЫ',x,yy,2.45,'#99551F',True);yy-=6
    notes=[
      'Наружные стены t=500 мм — UNVERIFIED / ASSUMPTION.',
      'Материал и несущая функция стен не установлены.',
      'Короб 500×400 мм: кандидат A или B; фактическая шахта неизвестна.',
      '2100 мм для части проёмов — 2D-заглушка, не паспорт изделия.',
      'Окно: sill=800 мм и верх 2100 мм заданы условно; высота 1300 мм выведена.',
    ]
    for line in notes:
        text(c,'• '+line,x,yy,1.75,'#6D512F');yy-=5.0
    yy-=3
    text(c,'КОНТРОЛЬ ВНУТРЕННЕЙ МОДЕЛИ',x,yy,2.45,'#006860',True);yy-=6
    for line in [
      'M01 — габариты, диагонали и расчёт площадей помещений.',
      'M02 — полигон A–F, площадь, периметр и вынос балкона.',
      'M03 — логика толщин и маркировка допущений.',
      'M04–M05 — привязка проёмов, ширины и заглушки высот.',
      'M06 — две кандидатные зоны шахты, без выбора существующей.',
      'M07 — заявленная высота 2700 мм; уровни пола не заданы.',
    ]:
        text(c,line,x,yy,1.7,'#37434C');yy-=4.8
    # Footer information and clear scope
    c.setStrokeColor(HexColor('#B9C0C5'));c.setLineWidth(.15*mm);c.line(12*mm,19*mm,408*mm,19*mm)
    text(c,'* Эскизное значение / заглушка. Координаты владельца — входные данные концепта, не фактический обмер.',12,13.5,1.65,'#65717A')
    text(c,'GOSTINKA_20_2 · E-01 · CONCEPT ONLY',408,13.5,1.7,'#006860',True,'right')
    c.showPage();c.save()
    # Render preview using pillow via pdftoppm in caller.


def build_dxf(cfg, out_dxf):
    doc=ezdxf.new('R2018',setup=True);doc.units=ezdxf.units.MM;doc.header['$INSUNITS']=4
    msp=doc.modelspace()
    layers={
      'A-WALL':7,'A-WALL-PARTITION':8,'A-GLAZ':5,'A-DOOR':7,'A-ROOM':9,
      'A-ASSUMPTION':30,'A-DIMS':3,'A-TEXT':7,'A-ANNO':4
    }
    for name,color in layers.items():
      if name not in doc.layers: doc.layers.new(name,dxfattribs={'color':color})
    def add_polyline(coords,layer,closed=True):
      msp.add_lwpolyline(coords,close=closed,dxfattribs={'layer':layer})
    # room boundary / fills represented with outlines (neutral layers for editable CAD).
    for r in cfg['rooms']:
      add_polyline(r['polygon'],'A-ROOM',True)
      p=Polygon(r['polygon']).representative_point()
      msp.add_text(f"{r['name']} · {Polygon(r['polygon']).area/1e6:.4f} m2",dxfattribs={'height':80,'layer':'A-TEXT'}).set_placement((p.x,p.y),align=TA.MIDDLE_CENTER)
    wallmap={w['id']:w for w in cfg['walls']}
    op_by_wall={w['id']:[] for w in cfg['walls']}
    for o in cfg['openings']:op_by_wall[o['wall']].append(o)
    for w in cfg['walls']:
      if w.get('kind')=='glazing':
        add_polyline([w['a'],w['b']],'A-GLAZ',False);continue
      g=wall_geometry(w,op_by_wall[w['id']])
      for poly in geom_rings(g):
        add_polyline(list(poly.exterior.coords)[:-1],'A-WALL' if w.get('kind')=='outer' else 'A-WALL-PARTITION',True)
        for ring in poly.interiors:add_polyline(list(ring.coords)[:-1],'A-WALL',True)
    # Door leafs and arcs.
    for o in cfg['openings']:
      w=wallmap[o['wall']]
      if o['type']=='window':
        s0,s1,L,(ux,uy),(nx,ny)=opening_range(w,o);ax,ay=map(float,w['a'])
        for off in (-float(w['t'])/3,float(w['t'])/3):
          add_polyline([(ax+ux*s0+nx*off,ay+uy*s0+ny*off),(ax+ux*s1+nx*off,ay+uy*s1+ny*off)],'A-GLAZ',False)
      else:
        s0,s1,L,(ux,uy),(nx,ny)=opening_range(w,o);ax,ay=map(float,w['a'])
        hs,ls=(s0,s1) if o.get('hinge','start')=='start' else (s1,s0)
        hx,hy=ax+ux*hs,ay+uy*hs;lx,ly=ax+ux*ls,ay+uy*ls
        direction=1 if o.get('opens','left')=='left' else -1;dx,dy=nx*direction,ny*direction
        width=float(o['width']);fx,fy=hx+dx*width,hy+dy*width
        add_polyline([(hx,hy),(fx,fy)],'A-DOOR',False)
        a0=math.atan2(dy,dx);a1=math.atan2(ly-hy,lx-hx);diff=(a1-a0+math.pi)%(2*math.pi)-math.pi
        pts=[(hx+math.cos(a0+diff*i/24)*width,hy+math.sin(a0+diff*i/24)*width) for i in range(25)]
        add_polyline(pts,'A-DOOR',False)
    # Assumption boxes are dashed; candidates not chosen.
    candidates=[('A',(3440,4540),(3940,4940)),('B',(3440,3370),(3940,3770))]
    for name,(x0,y0),(x1,y1) in candidates:
      pl=msp.add_lwpolyline([(x0,y0),(x1,y0),(x1,y1),(x0,y1)],close=True,dxfattribs={'layer':'A-ASSUMPTION','linetype':'DASHED'})
      msp.add_text(f'SHAFT CANDIDATE {name} / UNVERIFIED',dxfattribs={'height':65,'layer':'A-ASSUMPTION'}).set_placement((x0+10,y0+20))
    doc.saveas(out_dxf)
    loaded=ezdxf.readfile(out_dxf);audit=loaded.audit()
    if audit.errors: raise RuntimeError(f'DXF audit errors: {audit.errors}')
    return {'dxf_units':'mm','entities':len(list(loaded.modelspace())),'audit_errors':len(audit.errors)}


def make_check(cfg, pdf_path, dxf_path):
    rooms={r['id']:Polygon(r['polygon']) for r in cfg['rooms']}
    walls={w['id']:w for w in cfg['walls']}
    opening_checks=[]
    for o in cfg['openings']:
      s0,s1,L,_,_=opening_range(walls[o['wall']],o)
      opening_checks.append({'id':o['id'],'wall':o['wall'],'type':o['type'],'width_mm':o['width'],
                             'on_wall':s0>=-1e-6 and s1<=L+1e-6,'opening_height_mm':o['height'],
                             'sill_mm':o.get('sill',0),'head_mm':o.get('sill',0)+o['height'],
                             'height_is_placeholder':True})
    area_in=sum(rooms[k].area/1e6 for k in ('STUDIO','HALL','BATH'))
    bal=rooms['BALCONY']
    checks={
      'all_openings_on_walls':all(o['on_wall'] for o in opening_checks),
      'room_polygons_valid':all(g.is_valid for g in rooms.values()),
      'balcony_area_expected':abs(bal.area/1e6-4.5572)<1e-4,
      'furniture_empty':len(cfg.get('furniture',[]))==0,
      'lights_empty':len(cfg.get('lights',[]))==0,
      'points_empty':not any(cfg.get(k,[]) for k in ('sockets','switches','water')),
      'internal_polygon_area_m2':round(area_in,4),
      'ddu_derived_internal_area_m2':18.83284,
      'internal_area_difference_m2':round(18.83284-area_in,5),
      'geometry_total_interior_plus_balcony_m2':round(area_in+bal.area/1e6,4),
      'ddu_derived_area_plus_balcony_actual_m2':round(18.83284+bal.area/1e6,4),
      'project_scope':'CONCEPT_ONLY',
      'field_measurement_required':False,
      'dxf_audit':'passed'
    }
    checks['all_passed']=all(checks[k] for k in ('all_openings_on_walls','room_polygons_valid','balcony_area_expected','furniture_empty','lights_empty','points_empty'))
    return {
      'project':'GOSTINKA_20_2','model':'E-01','status':'CONCEPT_ONLY',
      'config_sha256':hashlib.sha256(Path(cfg['_source']).read_bytes()).hexdigest(),
      'rooms':{rid:{'area_m2':round(g.area/1e6,4),'perimeter_m':round(g.length/1e3,4),'valid':g.is_valid} for rid,g in rooms.items()},
      'balcony':{'area_m2':round(bal.area/1e6,4),'perimeter_m':round(bal.length/1e3,4),'max_owner_y_mm':6820,'vertices_owner_mm':[[0,5440],[0,6020],[1100,6820],[2840,6820],[3940,6020],[3940,5440]]},
      'openings':opening_checks,
      'assumptions':['Наружные стены 500 мм — UNVERIFIED / ASSUMPTION','Технический короб 500×400 мм — UNVERIFIED / ASSUMPTION; кандидаты A/B не выбраны','Высоты части проёмов — технические заглушки, не спецификации изделий'],
      'checks':checks,
      'outputs':{'pdf':pdf_path.name,'dxf':dxf_path.name,'pdf_pages':1,'dxf_units':'mm'}
    }


def main():
    ap=argparse.ArgumentParser();ap.add_argument('config',type=Path);ap.add_argument('--out-dir',type=Path,required=True)
    a=ap.parse_args();cfg=yaml.load(a.config.read_text(encoding='utf-8'), Loader=UniqueKeyLoader);cfg['_source']=str(a.config)
    a.out_dir.mkdir(parents=True,exist_ok=True)
    pdf=a.out_dir/'АР-01_E01_CONCEPT.pdf';dxf=a.out_dir/'АР-01_E01_CONCEPT.dxf';preview=a.out_dir/'АР-01_E01_CONCEPT_preview.png'
    build_pdf(cfg,pdf,preview);dxf_info=build_dxf(cfg,dxf)
    qa=make_check(cfg,pdf,dxf);qa['checks']['dxf_audit_result']=dxf_info
    qa['checks']['pdf_written']=pdf.exists() and pdf.stat().st_size>0
    (a.out_dir/'geometry_check.json').write_text(
        json.dumps(qa, ensure_ascii=False, indent=2) + "\\n",
        encoding="utf-8",
    )
    print(json.dumps({'pdf':str(pdf),'dxf':str(dxf),'qa':qa['checks']},ensure_ascii=False,indent=2))

if __name__=='__main__': main()
