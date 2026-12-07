#!/usr/bin/env python3
"""Build a concept-only, six-mode 3D preview for GOSTINKA_20_2 K2.

Reads the canonical apartment.yaml. Furniture meshes are generic visual envelopes,
not selected products or construction geometry. Planning coordinates remain in the
separate planning_reservations block; furniture[] is not modified.

Dependencies: pyyaml, shapely, trimesh, matplotlib, plotly, numpy, scipy, networkx, pygltflib.
"""
from __future__ import annotations
import argparse
import math
from pathlib import Path
from typing import Any

import yaml
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import triangulate
from trimesh.visual.texture import TextureVisuals
from trimesh.visual.material import PBRMaterial

OWNER_Y_MAX = 4940.0


def rgba(hex_color: str, alpha: float = 1.0):
    s = hex_color.lstrip('#')
    return [int(s[i:i+2], 16) / 255 for i in (0, 2, 4)] + [alpha]


def material(name: str, color: str, alpha: float = 1.0, roughness: float = .86):
    return PBRMaterial(
        name=name,
        baseColorFactor=rgba(color, alpha),
        metallicFactor=0.0,
        roughnessFactor=roughness,
        doubleSided=True,
        alphaMode='BLEND' if alpha < .999 else 'OPAQUE',
    )


class K2Builder:
    def __init__(self, cfg: dict[str, Any], mode: str):
        self.cfg = cfg
        self.mode = mode
        self.scene = trimesh.Scene()
        # item tuple: mesh, rgba, category, display label
        self.items: list[tuple[trimesh.Trimesh, list[float], str, str]] = []
        self.mat = {
            'outer': material('Outer wall · assumed 500 mm', '#D6D2CB'),
            'partition': material('Partition · sketch thickness', '#BFC2C1'),
            'floor': material('Interior floor · neutral placeholder', '#C9C6C0'),
            'bath_floor': material('Bathroom floor · neutral placeholder', '#B9BFBE'),
            'balcony_floor': material('Balcony floor · neutral placeholder', '#D5D2C9'),
            'glass': material('Glazing · conceptual transparent panel', '#87C6D4', .28, .25),
            'glass_line': material('Balcony glazing line · diagram marker only', '#4E9AAA', .86, .4),
            'screen': material('Projection screen · candidate only', '#27343D', .94, .34),
            'sofa': material('Generic sofa envelope · not selected', '#786B5E', 1.0, .9),
            'sofa_cushion': material('Generic sofa cushions · not selected', '#9B8B79', 1.0, .94),
            'mattress': material('Guest mattress · plan test, height placeholder', '#C77F68', .96, .96),
            'bed': material('Open sofa-bed sleeping surface · envelope', '#8CA9BE', 1.0, .94),
            'desk_top': material('Sit-stand tabletop · generic envelope', '#7B6958', 1.0, .72),
            'desk_frame': material('Sit-stand frame · generic, not selected', '#555C60', 1.0, .62),
            'chair': material('Office chair · reference envelope, not selected', '#454C50', 1.0, .82),
            'cabinet': material('Kitchen lower fronts · generic module envelopes', '#625F59', 1.0, .82),
            'cabinet_upper': material('Kitchen upper storage · conceptual cabinet envelopes', '#D4CEC4', 1.0, .9),
            'hood': material('Integrated extractor hood · generic reference envelope', '#59646A', 1.0, .6),
            'microwave': material('Countertop microwave · dimensional reference only', '#454B50', 1.0, .56),
            'worktop': material('Kitchen worktop · generic', '#D7D1C6', 1.0, .72),
            'appliance': material('Kitchen appliances · simple placeholders', '#424B50', 1.0, .56),
            'sport_mat': material('Exercise mat · 600×1800 reference only', '#7C9B72', .96, .95),
            'route': material('Shared aisle / route · diagram overlay', '#4B9CA6', .13, 1.0),
            'operator': material('Operator zone · diagram overlay', '#A78DC4', .12, 1.0),
            'guest_zone': material('Guest mattress envelope · diagram overlay', '#C77F68', .10, 1.0),
            'projector_ref': material('Projector reference marker · not an installed device', '#C28B4D', 1.0, .5),
            'treadmill': material('Folded treadmill · vertical storage candidate, not selected', '#56636A', 1.0, .62),
            'treadmill_detail': material('Treadmill folded-frame details · generic envelope', '#30383D', 1.0, .58),
        }
        self.fixed_start = 0
        self.mode_start = 0

    def add_mesh(self, mesh: trimesh.Trimesh, label: str, mat, category: str = 'fixed'):
        mesh.visual = TextureVisuals(material=mat)
        mesh.metadata['concept_name'] = label
        self.scene.add_geometry(mesh, geom_name=label, node_name=label)
        self.items.append((mesh, list(mat.baseColorFactor), category, label))
        return mesh

    def box_world(self, label: str, center, extents, mat, category: str = 'fixed'):
        m = trimesh.creation.box(extents=np.array(extents, dtype=float))
        m.apply_translation(np.array(center, dtype=float))
        return self.add_mesh(m, label, mat, category)

    def box_owner(self, label: str, xb, yb, zb, mat, category: str = 'mode'):
        """Box from owner coordinates X/Y-down and vertical Z-up, in millimetres."""
        x0, x1 = map(float, xb)
        y0, y1 = map(float, yb)
        z0, z1 = map(float, zb)
        centre = [(x0+x1)/2, (z0+z1)/2, (y0+y1)/2 - OWNER_Y_MAX]
        extents = [x1-x0, z1-z0, y1-y0]
        return self.box_world(label, centre, extents, mat, category)

    @staticmethod
    def world(x, cad_y, h):
        # glTF uses +Y as up. CAD Y becomes negative world Z.
        return [float(x), float(h), -float(cad_y)]

    def add_floor_poly(self, name, points, mat):
        poly = Polygon(points)
        if not poly.is_valid:
            poly = poly.buffer(0)
        top_y, bottom_y = 0.0, -60.0
        tri_polys = [t for t in triangulate(poly) if poly.covers(t.representative_point()) and poly.covers(t)]
        verts, faces = [], []
        for tri in tri_polys:
            coords = list(tri.exterior.coords)[:3]
            base = len(verts)
            verts.extend([self.world(x, y, top_y) for x, y in coords])
            verts.extend([self.world(x, y, bottom_y) for x, y in coords])
            faces.append([base, base+1, base+2])
            faces.append([base+5, base+4, base+3])
        ext = list(poly.exterior.coords)
        for a, b in zip(ext, ext[1:]):
            base = len(verts)
            verts.extend([
                self.world(a[0], a[1], top_y), self.world(b[0], b[1], top_y),
                self.world(b[0], b[1], bottom_y), self.world(a[0], a[1], bottom_y),
            ])
            faces.extend([[base,base+1,base+2],[base,base+2,base+3]])
        mesh = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=True)
        mesh.fix_normals()
        return self.add_mesh(mesh, name, mat, 'shell')

    def wall_block(self, wall, s0, s1, h0, h1, name, mat):
        if s1-s0 < .5 or h1-h0 < .5:
            return
        ax, ay = wall['a']; bx, by = wall['b']
        dx, dy = bx-ax, by-ay
        length = math.hypot(dx, dy)
        ux, uy = dx/length, dy/length
        mx, my = ax + ux*(s0+s1)/2, ay + uy*(s0+s1)/2
        t = float(wall['t'])
        seglen = s1-s0
        if abs(uy) < 1e-8:
            ext = [seglen, h1-h0, t]
        elif abs(ux) < 1e-8:
            ext = [t, h1-h0, seglen]
        else:
            raise ValueError(f"Non-orthogonal wall not supported: {wall['id']}")
        center = [mx, (h0+h1)/2, -my]
        self.box_world(name, center, ext, mat, 'shell')
        # static renders use a 950 mm cutaway; GLB retains full wall height
        self.items[-1] = (self.items[-1][0], self.items[-1][1], 'full_wall', self.items[-1][3])
        cut_top = 550.0
        render_h = min(h1, cut_top)-h0
        if render_h > .5:
            rex = list(ext); rex[1] = render_h
            rc = [mx, h0+render_h/2, -my]
            rm = trimesh.creation.box(extents=np.array(rex, dtype=float))
            rm.apply_translation(np.array(rc, dtype=float))
            rm.metadata['concept_name'] = name + ' · static cutaway'
            self.items.append((rm, list(mat.baseColorFactor), 'shell', name+' · static cutaway'))

    def add_walls(self):
        wallmap = {w['id']: w for w in self.cfg.get('walls', [])}
        op_by_wall = {}
        for op in self.cfg.get('openings', []):
            op_by_wall.setdefault(op['wall'], []).append(op)
        ceiling = float(self.cfg.get('meta', {}).get('ceiling_h', 2700))
        for wid, wall in wallmap.items():
            if wall.get('kind') == 'glazing':
                continue
            ax, ay = wall['a']; bx, by = wall['b']
            dx, dy = bx-ax, by-ay
            length = math.hypot(dx, dy)
            ux, uy = dx/length, dy/length
            openings=[]
            for op in op_by_wall.get(wid, []):
                cx, cy = op['center']
                sc = (cx-ax)*ux + (cy-ay)*uy
                half = float(op['width'])/2
                openings.append((sc-half, sc+half, op))
            openings.sort(key=lambda q:q[0])
            base_mat = self.mat['outer'] if wall.get('kind') == 'outer' else self.mat['partition']
            cursor = 0.0
            for s0, s1, op in openings:
                s0=max(0.0,s0); s1=min(length,s1)
                if s0>cursor:
                    self.wall_block(wall,cursor,s0,0,ceiling,f"{wid} · solid",base_mat)
                sill=float(op.get('sill',0.0))
                top=sill+float(op.get('height',2100.0))
                if sill>0:
                    self.wall_block(wall,s0,s1,0,sill,f"{op['id']} · sill block",base_mat)
                if top<ceiling:
                    self.wall_block(wall,s0,s1,top,ceiling,f"{op['id']} · header",base_mat)
                if op['type']=='window' or op['id']=='D-BALCONY':
                    mid_s=(s0+s1)/2
                    if abs(uy)<1e-8:
                        c=[ax+ux*mid_s,(sill+top)/2,-ay]
                        e=[s1-s0,max(10,top-sill),max(14,float(wall['t'])*.06)]
                    else:
                        c=[ax,(sill+top)/2,-(ay+uy*mid_s)]
                        e=[max(14,float(wall['t'])*.06),max(10,top-sill),s1-s0]
                    self.box_world(f"{op['id']} · conceptual glass insert",c,e,self.mat['glass'],'shell')
                cursor=max(cursor,s1)
            if cursor<length:
                self.wall_block(wall,cursor,length,0,ceiling,f"{wid} · solid",base_mat)

    def add_glazing(self):
        for w in self.cfg.get('walls', []):
            if w.get('kind')!='glazing':
                continue
            ax,ay=w['a']; bx,by=w['b']
            dx,dy=bx-ax,by-ay
            length=math.hypot(dx,dy)
            cx,cy=(ax+bx)/2,(ay+by)/2
            if abs(dy)<1e-7:
                self.box_world(f"{w['id']} · line marker, not a railing",[cx,9,-cy],[length,18,18],self.mat['glass_line'],'shell')
            elif abs(dx)<1e-7:
                self.box_world(f"{w['id']} · line marker, not a railing",[cx,9,-cy],[18,18,length],self.mat['glass_line'],'shell')
            else:
                direction=np.array([dx,0,-dy],float); direction/=np.linalg.norm(direction)
                side=np.array([direction[2],0,-direction[0]])
                up=np.array([0,1,0]); corners=[]
                for along,off,h in [(-length/2,-9,0),(length/2,-9,0),(length/2,9,0),(-length/2,9,0),
                                    (-length/2,-9,18),(length/2,-9,18),(length/2,9,18),(-length/2,9,18)]:
                    p=np.array([cx,0,-cy])+direction*along+side*off+up*h
                    corners.append(p)
                faces=[[0,1,2],[0,2,3],[4,6,5],[4,7,6],[0,4,5],[0,5,1],[1,5,6],[1,6,2],[2,6,7],[2,7,3],[3,7,4],[3,4,0]]
                m=trimesh.Trimesh(vertices=corners,faces=faces,process=True); m.fix_normals()
                self.add_mesh(m,f"{w['id']} · line marker, not a railing",self.mat['glass_line'],'shell')

    def add_floors_and_shell(self):
        floors={'floor_main':self.mat['floor'],'floor_bath':self.mat['bath_floor'],'floor_balcony':self.mat['balcony_floor']}
        for room in self.cfg.get('rooms',[]):
            self.add_floor_poly(f"Floor · {room['id']} · {room['name']}",room['polygon'],floors.get(room.get('floor'),self.mat['floor']))
        self.add_walls(); self.add_glazing()

    def add_screen_and_kitchen(self):
        cand=self.cfg['planning_reservations']['coordinated_layout_candidate_02']
        av=cand['av_sports_alternative_test']
        sc=av['screen_candidate']
        vertical=cand['vertical_coordination']
        xb=sc['bounds_owner_mm']['x']
        wall_y=float(sc['bounds_owner_mm']['y'][0])
        image_height=float(sc['image_size_mm'][1])
        image_center=float(sc['center_z_mm'])
        screen_z=[image_center-image_height/2,image_center+image_height/2]
        self.box_owner('Retractable screen · 1600×900 · candidate, not selected',xb,[wall_y-12,wall_y+10],screen_z,self.mat['screen'],'fixed')
        eye=av['sofa_wide_aisle_option']['seated_eye_reference_owner_mm']
        sphere=trimesh.creation.icosphere(subdivisions=2,radius=45)
        sphere.apply_translation([float(eye['x']),80,float(eye['y'])-OWNER_Y_MAX])
        self.add_mesh(sphere,'Seated-view point · XY reference only, height not specified',self.mat['projector_ref'],'fixed')
        proj=self.cfg.get('projection',{}).get('projector',{})
        lens=proj.get('lens_reference_owner_mm')
        if lens:
            sph=trimesh.creation.icosphere(subdivisions=2,radius=50)
            sph.apply_translation([float(lens[0]),float(lens[2]),float(lens[1])-OWNER_Y_MAX])
            self.add_mesh(sph,'Projector lens coordinate · reference only, no device model',self.mat['projector_ref'],'fixed')

        # East-wall kitchen: base envelopes, appliances and the vertical elevation
        # are read from the canonical K2 reservation block in apartment.yaml.
        kitchen=cand['kitchen_modules']
        mods=kitchen['sequence_along_y']
        kv=vertical['kitchen_visual_envelopes']
        upper=vertical['kitchen_upper_elevation']
        x0,x1=map(float,kitchen['bounds_owner_mm']['x'])
        carcass_z=kv['base_carcass_z_mm']
        worktop_z=kv['worktop_z_mm']
        for key,label in [('sink_base','Sink module · 600 mm'),('two_zone_hob_base','Domino module · 400 mm'),('preparation_base','Preparation module · 800 mm')]:
            m=mods[key]; y0,y1=map(float,m['y'])
            self.box_owner(label,[x0,x1],[y0,y1],carcass_z,self.mat['cabinet'],'fixed')
            self.box_owner(label+' · worktop',[x0,x1],[y0,y1],worktop_z,self.mat['worktop'],'fixed')
        fridge=mods['refrigerator_column']; fy0,fy1=map(float,fridge['y'])
        self.box_owner('Refrigerator column · generic 600-mm envelope',[x0,x1],[fy0,fy1],kv['refrigerator_column_z_mm'],self.mat['cabinet'],'fixed')
        sy0,sy1=map(float,mods['sink_base']['y'])
        self.box_owner('Sink bowl · placeholder',[3500,3790],[sy0+125,sy1-125],[worktop_z[1],worktop_z[1]+30],self.mat['appliance'],'fixed')
        hy0,hy1=map(float,mods['two_zone_hob_base']['y'])
        self.box_owner('Two-zone hob · 51-mm height reference',[3500,3820],[hy0+35,hy1-35],kv['hob_z_mm'],self.mat['appliance'],'fixed')
        py0,py1=map(float,mods['preparation_base']['y'])
        self.box_owner('Kettle envelope · 248-mm height reference',[3400,3612],[py0+70,py0+220],kv['kettle_z_mm'],self.mat['appliance'],'fixed')
        self.box_owner('Coffee-machine envelope · 340-mm height reference',[3400,3630],[py0+280,py0+710],kv['coffee_machine_z_mm'],self.mat['appliance'],'fixed')

        # Upper cabinets, integrated hood and separate microwave shelf are
        # presentation envelopes read from the canonical K2 elevation in YAML.
        front_x0,wall_x=map(float,upper['upper_cabinet_front_projection_bounds_owner_mm']['x'])
        top_closure=upper['top_closure_to_ceiling_z_mm']
        main_z0,main_z1=map(float,upper['main_upper_band_z_mm'])
        microwave_shelf=upper['microwave_open_shelf_platform']
        for bay in upper['upper_bays']:
            bay_id=bay['id']
            y0,y1=map(float,bay['y_bounds_owner_mm'])
            if bay_id=='SINK_STORAGE':
                z0,z1=map(float,bay['z_bounds_mm'])
                self.box_owner('Upper cabinet · sink storage · conceptual',[front_x0,wall_x],[y0,y1],[z0,z1],self.mat['cabinet_upper'],'fixed')
                self.box_owner('Top closure · sink cabinet to ceiling',[front_x0,wall_x],[y0,y1],top_closure,self.mat['cabinet_upper'],'fixed')
            elif bay_id=='INTEGRATED_HOOD':
                hood_bottom=float(bay['hood_underside_z_mm'])
                hood_height=float(bay['hood_cabinet_min_install_height_mm'])
                hood_depth=float(bay['hood_body_depth_x_mm'])
                hood_x0=wall_x-hood_depth
                # The 435-mm value is the minimum installation-cabinet height
                # from a Bosch dimensional example, not the physical hood body.
                self.box_owner('Upper cabinet envelope above hood · internal duct/storage layout unresolved',[front_x0,wall_x],[y0,y1],[hood_bottom+hood_height,main_z1],self.mat['cabinet_upper'],'fixed')
                self.box_owner('Integrated extractor hood installation envelope · min 435-mm cabinet-height reference',[hood_x0,wall_x],[y0,y1],[hood_bottom,hood_bottom+hood_height],self.mat['hood'],'fixed')
                self.box_owner('Top closure · hood cabinet to ceiling',[front_x0,wall_x],[y0,y1],top_closure,self.mat['cabinet_upper'],'fixed')
            elif bay_id=='PREPARATION_OPEN_APPLIANCE_ZONE':
                # No enclosed cabinet in this bay: a freestanding microwave is
                # shown on a separate, open wall platform, not inside a cubby.
                platform=microwave_shelf['bounds_owner_mm']
                px0,px1=map(float,platform['x'])
                py0,py1=map(float,platform['y'])
                pz0,pz1=map(float,microwave_shelf['shelf_board_z_mm'])
                self.box_owner('Separate open microwave platform · not a cabinet shelf',[px0,px1],[py0,py1],[pz0,pz1],self.mat['cabinet_upper'],'fixed')
                device=microwave_shelf['reference_device']['bounds_owner_mm']
                dx=list(map(float,device['x'])); dy=list(map(float,device['y'])); dz=list(map(float,device['z']))
                self.box_owner('Freestanding microwave · 260×442×345 reference only',[dx[0],dx[1]],[dy[0],dy[1]],[dz[0],dz[1]],self.mat['microwave'],'fixed')
            elif bay_id=='REFRIGERATOR_OVERHEAD':
                z0,z1=map(float,bay['z_bounds_mm'])
                self.box_owner('Upper cabinet · above refrigerator',[front_x0,wall_x],[y0,y1],[z0,z1],self.mat['cabinet_upper'],'fixed')
                f0,f1=map(float,bay['top_closure_z_mm'])
                self.box_owner('Top closure · refrigerator cabinet to ceiling',[front_x0,wall_x],[y0,y1],[f0,f1],self.mat['cabinet_upper'],'fixed')

    def add_folded_treadmill(self):
        # Hall storage candidate from planning_reservations.sport_storage_candidates.
        # The complete 660×570×1660 mm reservation is kept; internal details are
        # deliberately schematic because the exact treadmill model is not selected.
        storage=self.cfg['planning_reservations']['sport_storage_candidates']['treadmill_vertical_hall_bay']
        b=storage['bounds_owner_mm']
        x0,x1=map(float,b['x']); y0,y1=map(float,b['y'])
        z1=float(storage['size_mm'][2])
        cx=(x0+x1)/2; cy=(y0+y1)/2
        self.box_owner('Folded treadmill · vertical hall storage · 660×570×1660 candidate envelope',
                       [x0+65,x1-65],[y0+90,y1-90],[120,z1-90],self.mat['treadmill'],'fixed')
        self.box_owner('Folded treadmill · floor stabiliser',[x0+15,x1-15],[y0+15,y0+95],[0,85],
                       self.mat['treadmill_detail'],'fixed')
        self.box_owner('Folded treadmill · upper handle/hinge block',[x0+95,x1-95],[y1-145,y1-65],
                       [z1-260,z1-110],self.mat['treadmill_detail'],'fixed')
        for side_x in (x0+75,x1-115):
            self.box_owner('Folded treadmill · side rail indication',[side_x,side_x+40],
                           [cy-35,cy+35],[z1-430,z1-160],self.mat['treadmill_detail'],'fixed')

    def add_route_and_zones(self):
        cand=self.cfg['planning_reservations']['coordinated_layout_candidate_02']
        route=cand['balcony_route']['segments_owner_mm']
        for key,label in [('ENTRY_TRANSFER','Entry transfer · 1023 mm'),('KITCHEN_AISLE_SHARED','Shared kitchen/route aisle · 1067 mm'),('BALCONY_APPROACH','Balcony approach · 1027 mm')]:
            b=route[key]
            self.box_owner(label,b['x'],b['y'],[3,8],self.mat['route'],'fixed')
        op=cand['operator_clearance']['bounds_owner_mm']
        self.box_owner('Operator reservation · 800×850',[float(op['x'][0]),float(op['x'][1])],[float(op['y'][0]),float(op['y'][1])],[5,11],self.mat['operator'],'fixed')

    def add_sofa(self, opened: bool):
        cand=self.cfg['planning_reservations']['coordinated_layout_candidate_02']
        s=cand['sofa_bed']
        if opened:
            b=s['opened_sleeping_surface_bounds_owner_mm']; xb,yb=b['x'],b['y']
            self.box_owner('Open sofa-bed base · 2000×1400 planning envelope',xb,yb,[0,270],self.mat['sofa'],'mode')
            self.box_owner('Open sofa-bed mattress surface · 2000×1400 planning envelope',xb,yb,[270,410],self.mat['bed'],'mode')
        else:
            b=s['folded_body_bounds_owner_mm']; x0,x1=map(float,b['x']); y0,y1=map(float,b['y'])
            # Generic, simplified sofa massing within the accepted 2000×1000×900 envelope.
            self.box_owner('Folded sofa base · 2000×1000×900 control envelope',[x0,x1],[y0,y1],[0,420],self.mat['sofa'],'mode')
            self.box_owner('Seat cushion · generic placeholder',[x0+160,x1-160],[y0+30,y1-220],[420,525],self.mat['sofa_cushion'],'mode')
            self.box_owner('Back cushion · north-facing seat orientation',[x0+160,x1-160],[y1-260,y1],[420,900],self.mat['sofa_cushion'],'mode')
            self.box_owner('Left arm · generic placeholder',[x0,x0+170],[y0+25,y1],[420,720],self.mat['sofa'],'mode')
            self.box_owner('Right arm · generic placeholder',[x1-170,x1],[y0+25,y1],[420,720],self.mat['sofa'],'mode')

    def add_desk_and_chair(self, active: bool, table_height_mm: float | None = None, include_chair: bool = True):
        cand=self.cfg['planning_reservations']['coordinated_layout_candidate_02']
        d=cand['desk']; b=d['bounds_owner_mm']; xb=list(map(float,b['x'])); yb=list(map(float,b['y']))
        # Scenario heights come from K2 vertical_coordination: seated 607 mm,
        # standing 1002 mm, upper stow 1267 mm. Stow is never a work preset.
        top_h=float(table_height_mm if table_height_mm is not None else (607.0 if active else 1267.0))
        under=top_h-22.0
        self.box_owner(f'Sit-stand tabletop · 1200×800 · top Z={top_h:.0f} mm (scenario only)',xb,yb,[under,top_h],self.mat['desk_top'],'mode')
        # Generic two-leg supports. Crossbars and exact underframe geometry are not represented.
        legw=70.0
        for i,x in enumerate([xb[0]+85,xb[1]-155],1):
            self.box_owner(f'Generic sit-stand support {i} · not selected',[x,x+legw],[yb[0]+55,yb[1]-55],[0,under-5],self.mat['desk_frame'],'mode')
            self.box_owner(f'Generic desk foot {i} · not selected',[x-85,x+legw+85],[yb[0]+45,yb[1]-45],[0,55],self.mat['desk_frame'],'mode')
        if not include_chair:
            return
        chair=cand['desk']['chair_reference']
        cb=chair['active_operator_bounds_owner_mm'] if active else chair['stowed_under_table_bounds_owner_mm']
        x0,x1=map(float,cb['x']); y0,y1=map(float,cb['y'])
        cx=(x0+x1)/2; cy=(y0+y1)/2
        self.box_owner('Office chair seat · generic visual envelope',[cx-230,cx+230],[cy-235,cy+235],[440,500],self.mat['chair'],'mode')
        self.box_owner('Office chair back · generic visual envelope',[cx-235,cx+235],[cy+235,cy+300],[500,1050],self.mat['chair'],'mode')
        self.box_owner('Office chair base · generic visual envelope',[cx-260,cx+260],[cy-260,cy+260],[80,130],self.mat['desk_frame'],'mode')
        for i,(dx,dy) in enumerate([(-190,-190),(190,-190),(-190,190),(190,190)],1):
            self.box_owner(f'Office chair caster leg {i} · schematic',[cx+dx-20,cx+dx+20],[cy+dy-20,cy+dy+20],[120,430],self.mat['desk_frame'],'mode')

    def add_guest_mattress(self):
        cand=self.cfg['planning_reservations']['coordinated_layout_candidate_02']
        b=cand['guest_air_mattress']['bounds_owner_mm']
        self.box_owner('Guest inflatable mattress · 2000×1600 plan test; 180-mm height is visual placeholder',b['x'],b['y'],[0,180],self.mat['mattress'],'mode')

    def add_sport_mat(self):
        cand=self.cfg['planning_reservations']['coordinated_layout_candidate_02']['av_sports_alternative_test']['sports_test']
        aisle=cand['shared_strip_bounds_owner_mm']
        # Orient 600 mm across the shared aisle and 1800 mm along its length.
        x0,x1=map(float,aisle['x']); y0,y1=map(float,aisle['y'])
        mx=(x0+x1)/2; my=(y0+y1)/2
        self.box_owner('Exercise mat · 600×1800 reference; kitchen and through-route paused',[mx-300,mx+300],[my-900,my+900],[0,12],self.mat['sport_mat'],'mode')

    def build(self):
        self.add_floors_and_shell()
        self.add_screen_and_kitchen()
        self.add_folded_treadmill()
        self.add_route_and_zones()
        self.fixed_start=0; self.mode_start=len(self.items)
        if self.mode=='GUEST_NIGHT':
            self.add_sofa(True); self.add_desk_and_chair(False); self.add_guest_mattress()
        elif self.mode=='OWNER_SLEEP':
            self.add_sofa(True); self.add_desk_and_chair(False)
        elif self.mode=='ACTIVE_WORK':
            self.add_sofa(False); self.add_desk_and_chair(True, table_height_mm=607.0)
        elif self.mode=='STANDING_WORK':
            self.add_sofa(False); self.add_desk_and_chair(False, table_height_mm=1002.0, include_chair=False)
        elif self.mode=='SPORT_ONLY':
            self.add_sofa(False); self.add_desk_and_chair(False); self.add_sport_mat()
        elif self.mode=='FULL_CANDIDATE_LAYOUT':
            self.add_sofa(False); self.add_desk_and_chair(False)
        else:  # DAILY_IDLE
            self.add_sofa(False); self.add_desk_and_chair(False)
        # Export dimensions in metres. Mesh data remains mm until this point.
        self.scene.apply_scale(.001)
        return self


MODE_INFO = {
    'DAILY_IDLE': ('ДЕНЬ · РАБОЧЕЕ МЕСТО НЕ ИСПОЛЬЗУЕТСЯ', 'Диван сложен; кресло условно задвинуто под поднятый стол; кухня и маршрут доступны. Спорт — отдельный подрежим.'),
    'ACTIVE_WORK': ('РАБОТА СИДЯ', 'Стол на персональном расчётном ориентире607 мм; кресло в операторской зоне. Ориентир не заменяет индивидуальную настройку.'),
    'STANDING_WORK': ('РАБОТА СТОЯ', 'Стол на персональном расчётном ориентире1002 мм; кресло не показано, место его парковки не задано.'),
    'OWNER_SLEEP': ('СОН ВЛАДЕЛЬЦА', 'Диван разложен; гостевой матрас убран. Кухонный проход и маршрут остаются геометрически свободными.'),
    'GUEST_NIGHT': ('ГОСТЕВАЯ НОЧЬ', 'Диван и тестовый матрас разложены одновременно. Работа, спорт и приготовление пищи у мойки/панели/подготовки отключены.'),
    'SPORT_ONLY': ('СПОРТ · ОТДЕЛЬНЫЙ РЕЖИМ', 'Коврик 600×1800 мм в общей полосе. Кухня и сквозной проход по этой полосе на время тренировки не используются.'),
    'FULL_CANDIDATE_LAYOUT': ('ВСЯ КВАРТИРА · КАНДИДАТЫ', 'Единая сцена: сложенный диван, подъёмный стол, кресло под столом, вся кухня, холодильник и сложенная вертикально дорожка в прихожей.'),
}


def render_png(builder: K2Builder, output: Path, top: bool = False):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig=plt.figure(figsize=(15,10),dpi=140)
    ax=fig.add_subplot(111,projection='3d')
    ax.set_proj_type('persp')
    polys=[]; colors=[]
    for mesh,color,cat,label in builder.items:
        # Full-height walls are skipped in PNG; their 550-mm cutaway copies remain.
        if cat=='full_wall':
            continue
        v=mesh.vertices.copy()
        # world -> plot axes: x, owner Y-down, elevation (metres)
        xyz=np.column_stack([v[:,0], v[:,2]+OWNER_Y_MAX, v[:,1]])/1000.0
        rgba0=np.array(color,dtype=float)
        if rgba0.max()>1: rgba0=rgba0/255
        polys.extend(list(xyz[mesh.faces])); colors.extend([tuple(rgba0)]*len(mesh.faces))
    ax.add_collection3d(Poly3DCollection(polys,facecolors=colors,edgecolors=(.12,.15,.17,.10),linewidths=.045))
    ax.set_xlim(-.45,4.55); ax.set_ylim(-.45,7.05); ax.set_zlim(-.12,2.95)
    ax.invert_yaxis()  # owner Y increases downward from the entry-side origin
    ax.set_box_aspect((5.0,7.5,3.0))
    if top:
        ax.view_init(elev=88,azim=-90)
        view='ВИД СВЕРХУ'
    else:
        ax.view_init(elev=35,azim=-54)
        view='АКСОНОМЕТРИЯ'
    title,desc=MODE_INFO[builder.mode]
    ax.set_title(f'GOSTINKA_20_2 · K2 · {title} · {view}',pad=18,fontsize=15,fontweight='bold')
    ax.set_xlabel('X, м',labelpad=5); ax.set_ylabel('Y владельца, м (вниз)',labelpad=5)
    if top:
        ax.set_zticks([]); ax.set_zlabel('')
    else:
        ax.set_zlabel('Высота, м',labelpad=5)
    ax.text(1.95,3.3,.06,'СТУДИЯ',fontsize=8,ha='center')
    ax.text(.9,.85,.06,'ПРИХОЖАЯ',fontsize=7,ha='center')
    ax.text(2.95,.85,.06,'САНУЗЕЛ',fontsize=7,ha='center')
    ax.text(1.95,6.1,.06,'БАЛКОН',fontsize=7,ha='center')
    fig.text(.02,.035,desc,fontsize=8)
    fig.text(.02,.012,'CONCEPT ONLY · типовые визуальные оболочки, не выбранные изделия. Высоты 3D-объектов-заглушек отмечены в README.',fontsize=7)
    ax.grid(False)
    fig.tight_layout(rect=(0,.06,1,.96))
    fig.savefig(output,bbox_inches='tight',facecolor='white')
    plt.close(fig)


def mesh_trace(go, mesh, color, label, category):
    v=mesh.vertices
    # glTF world -> Plotly axes, in metres; owner Y axis increases down the plan.
    x=v[:,0]/1000.0
    y=(v[:,2]+OWNER_Y_MAX)/1000.0
    z=v[:,1]/1000.0
    f=mesh.faces
    c=np.array(color,dtype=float)
    if c.max()>1: c=c/255.0
    hexcolor='#%02x%02x%02x'%tuple(np.clip(np.round(c[:3]*255),0,255).astype(int))
    return go.Mesh3d(
        x=x,y=y,z=z,i=f[:,0],j=f[:,1],k=f[:,2],color=hexcolor,opacity=float(c[3]),
        name=label,legendgroup=category,showlegend=False,
        hovertemplate=f'{label}<extra>{category}</extra>',flatshading=True,
        lighting=dict(ambient=.76,diffuse=.58,specular=.10,roughness=.92),
        lightposition=dict(x=1000,y=3500,z=5000),
    )


def render_interactive(builders: dict[str,K2Builder], output: Path):
    import plotly.graph_objects as go
    fig=go.Figure()
    trace_modes=[]
    fixed_added=False
    for mode,b in builders.items():
        for mesh,color,category,label in b.items:
            # GLB keeps full-height walls; the browser viewer uses only the
            # 550-mm cutaway copies so that the room interior remains visible.
            if category == 'full_wall':
                continue
            if category in ('shell','fixed'):
                if fixed_added:
                    continue
                key='FIXED'
            else:
                key=mode
            fig.add_trace(mesh_trace(go,mesh,color,label,key))
            trace_modes.append(key)
        fixed_added=True
    menu_labels = {'DAILY_IDLE':'День / idle','ACTIVE_WORK':'Работа сидя','STANDING_WORK':'Работа стоя','OWNER_SLEEP':'Сон владельца','GUEST_NIGHT':'Гостевая ночь','SPORT_ONLY':'Спорт-only','FULL_CANDIDATE_LAYOUT':'Вся квартира · кандидаты'}
    buttons=[]
    for mode,(title,desc) in MODE_INFO.items():
        visible=[(k=='FIXED' or k==mode) for k in trace_modes]
        buttons.append(dict(
            label=menu_labels[mode],
            method='update',
            args=[{'visible':visible},{'title':f'GOSTINKA_20_2 · K2 · {title}<br><sup>{desc}</sup>'}],
        ))
    initial_title,initial_desc=MODE_INFO['DAILY_IDLE']
    fig.update_layout(
        title=dict(text=f'GOSTINKA_20_2 · K2 · {initial_title}<br><sup>{initial_desc}</sup>',x=.03,xanchor='left',font=dict(size=19)),
        margin=dict(l=0,r=0,t=110,b=0),paper_bgcolor='#F5F5F2',plot_bgcolor='#F5F5F2',
        legend=dict(title='Объекты · наведите курсор',x=.01,y=.98,bgcolor='rgba(255,255,255,.82)',font=dict(size=10)),
        updatemenus=[dict(type='dropdown',direction='down',x=.99,y=.99,xanchor='right',yanchor='top',buttons=buttons,showactive=True)],
        scene=dict(
            xaxis=dict(title='X, м',range=[-.45,4.55],backgroundcolor='#F5F5F2',gridcolor='#D7D8D6'),
            yaxis=dict(title='Y владельца, м (вниз)',range=[-.45,7.05],autorange='reversed',backgroundcolor='#F5F5F2',gridcolor='#D7D8D6'),
            zaxis=dict(title='Высота, м',range=[-.12,2.95],backgroundcolor='#F5F5F2',gridcolor='#D7D8D6'),
            aspectmode='manual',aspectratio=dict(x=1.0,y=1.5,z=.62),
            camera=dict(eye=dict(x=1.45,y=-1.75,z=1.55),up=dict(x=0,y=0,z=1),projection=dict(type='orthographic')),
            dragmode='orbit'),
        uirevision='gostinka-k2-four-modes',
        annotations=[dict(text='Интерактивная сцена: стены срезаны до 550 мм для обзора интерьера; GLB сохраняют полную высоту 2700 мм. Вращение, панорамирование и масштабирование доступны; двери не анимируются.',xref='paper',yref='paper',x=.01,y=.015,showarrow=False,font=dict(size=10,color='#53616A'))],
    )
    fig.write_html(output,include_plotlyjs=True,full_html=True,config={'displaylogo':False,'responsive':True,'scrollZoom':True})


def validate_cfg(cfg):
    planning=cfg.get('planning_reservations',{})
    if 'coordinated_layout_candidate_02' not in planning:
        raise ValueError('Canonical YAML has no planning_reservations.coordinated_layout_candidate_02 section.')
    cand=planning['coordinated_layout_candidate_02']
    for key in ['kitchen_modules','desk','operator_clearance','sofa_bed','guest_air_mattress','balcony_route','vertical_coordination']:
        if key not in cand:
            raise ValueError(f'Missing K2 field: {key}')
    vertical=cand['vertical_coordination']
    if 'kitchen_upper_elevation' not in vertical or 'microwave_open_shelf_platform' not in vertical['kitchen_upper_elevation']:
        raise ValueError('Missing K2 kitchen_upper_elevation or microwave_open_shelf_platform.')
    av=cand.get('av_sports_alternative_test', {})
    screen=av.get('screen_candidate', {})
    for key in ['bounds_owner_mm', 'image_size_mm', 'center_z_mm']:
        if key not in screen:
            raise ValueError(f'Missing av_sports_alternative_test.screen_candidate.{key}')
    if len(screen['image_size_mm']) != 2 or len(screen['bounds_owner_mm'].get('x', [])) != 2:
        raise ValueError('K2 screen dimensions or X bounds are malformed.')
    sofa=cand['sofa_bed']
    if list(sofa['folded_body_bounds_owner_mm']['y']) != [3940,4940]:
        raise ValueError('Unexpected K2 folded sofa Y bounds; review current candidate before rendering.')
    if list(sofa['opened_sleeping_surface_bounds_owner_mm']['y']) != [3540,4940]:
        raise ValueError('Unexpected K2 open sofa bounds; review current candidate before rendering.')
    treadmill=planning.get('sport_storage_candidates',{}).get('treadmill_vertical_hall_bay')
    if not treadmill or list(treadmill.get('size_mm',[])) != [660,570,1660]:
        raise ValueError('Missing or changed folded treadmill hall-storage candidate; review before rendering.')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('config',type=Path,help='Canonical apartment.yaml from the repository')
    ap.add_argument('--out-dir',type=Path,default=None)
    args=ap.parse_args()
    cfg=yaml.safe_load(args.config.read_text(encoding='utf-8'))
    validate_cfg(cfg)
    out=args.out_dir or args.config.parent/'3d_preview'/'k2_modes'
    out.mkdir(parents=True,exist_ok=True)
    builders={}
    for mode in MODE_INFO:
        b=K2Builder(cfg,mode).build()
        builders[mode]=b
        glb=out/f'GOSTINKA_20_2_K2_{mode}.glb'
        b.scene.export(glb,file_type='glb')
        if mode!='SPORT_ONLY':
            render_png(b,out/f'GOSTINKA_20_2_K2_{mode}_AXONO.png',False)
            render_png(b,out/f'GOSTINKA_20_2_K2_{mode}_TOP.png',True)
        print(f'{mode}: {glb.name} ({glb.stat().st_size} bytes)')
    html=out/'GOSTINKA_20_2_K2_MODES_INTERACTIVE.html'
    render_interactive(builders,html)
    print(f'HTML: {html} ({html.stat().st_size} bytes)')

if __name__=='__main__':
    main()
