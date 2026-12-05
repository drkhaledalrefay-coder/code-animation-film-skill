"""Tiny helpers for building shader node trees in code."""
import bpy


class NT:
    def __init__(self, mat):
        mat.use_nodes = True
        self.mat = mat
        self.t = mat.node_tree
        self.t.nodes.clear()
        self.x = 0

    def n(self, kind, **inputs):
        node = self.t.nodes.new(kind)
        node.location = (self.x, 0); self.x += 200
        for k, v in inputs.items():
            if k.startswith('_'):
                setattr(node, k[1:], v)
            else:
                self.set(node.inputs[k], v)
        return node

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif isinstance(v, bpy.types.Node):
            self.t.links.new(v.outputs[0], sock)
        else:
            sock.default_value = v

    def link(self, a, b):
        self.set(b, a)

    def math(self, op, a, b=0.0, clamp=False):
        m = self.n('ShaderNodeMath', _operation=op, _use_clamp=clamp)
        self.set(m.inputs[0], a); self.set(m.inputs[1], b)
        return m.outputs[0]

    def vmath(self, op, a, b=(0, 0, 0)):
        m = self.n('ShaderNodeVectorMath', _operation=op)
        self.set(m.inputs[0], a); self.set(m.inputs[1], b)
        return m.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else m.outputs['Vector']

    def mix(self, fac, a, b, dtype='RGBA', blend='MIX'):
        m = self.n('ShaderNodeMix', _data_type=dtype)
        if dtype == 'RGBA':
            m.blend_type = blend
            ins = [i for i in m.inputs if i.type == 'RGBA']
            out = [o for o in m.outputs if o.type == 'RGBA'][0]
        else:
            ins = [i for i in m.inputs if i.type == 'VALUE'][1:]
            out = [o for o in m.outputs if o.type == 'VALUE'][0]
        self.set(m.inputs['Factor'], fac)
        self.set(ins[0], a); self.set(ins[1], b)
        return out

    def maprange(self, v, a, b, c=0.0, d=1.0, interp='LINEAR', clamp=True):
        m = self.n('ShaderNodeMapRange', _interpolation_type=interp, _clamp=clamp)
        self.set(m.inputs['Value'], v)
        m.inputs['From Min'].default_value = a; m.inputs['From Max'].default_value = b
        self.set(m.inputs['To Min'], c); self.set(m.inputs['To Max'], d)
        return m.outputs['Result']

    def noise(self, vec, scale, detail=4, rough=0.55, dim='3D', w=None):
        m = self.n('ShaderNodeTexNoise', _noise_dimensions=dim)
        if vec is not None:
            self.set(m.inputs['Vector'], vec)
        m.inputs['Scale'].default_value = scale
        m.inputs['Detail'].default_value = detail
        m.inputs['Roughness'].default_value = rough
        if w is not None:
            self.set(m.inputs['W'], w)
        return m

    def voronoi(self, vec, scale, feature='F1', dist='EUCLIDEAN', rand=1.0):
        m = self.n('ShaderNodeTexVoronoi', _feature=feature, _distance=dist)
        if vec is not None:
            self.set(m.inputs['Vector'], vec)
        m.inputs['Scale'].default_value = scale
        m.inputs['Randomness'].default_value = rand
        return m

    def ramp(self, fac, stops):
        r = self.n('ShaderNodeValToRGB')
        self.set(r.inputs['Fac'], fac)
        el = r.color_ramp.elements
        while len(el) > 1:
            el.remove(el[-1])
        el[0].position = stops[0][0]; el[0].color = stops[0][1]
        for p, c in stops[1:]:
            e = el.new(p); e.color = c
        return r.outputs['Color']

    def attr(self, name, kind='GEOMETRY'):
        a = self.n('ShaderNodeAttribute', _attribute_type=kind, _attribute_name=name)
        return a

    def out(self, shader, disp=None):
        o = self.n('ShaderNodeOutputMaterial')
        self.set(o.inputs['Surface'], shader)
        if disp is not None:
            self.set(o.inputs['Displacement'], disp)
        return o


def principled(nt, **kw):
    p = nt.n('ShaderNodeBsdfPrincipled')
    for k, v in kw.items():
        nt.set(p.inputs[k], v)
    return p
