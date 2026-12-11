# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063

"""Create or read the editable Boolean node group driving the DQI leaf compiler."""
import argparse
import json
from pathlib import Path
import sys
import bpy

NAME="DQI | Selected inverse in GF(8)"
INPUTS=["x0","x1","x2","selector"]
OUTPUTS=["y0","y1","y2"]


def build(spec):
    tree=bpy.data.node_groups.new(NAME,"GeometryNodeTree")
    for label in INPUTS:
        tree.interface.new_socket(name=label,in_out="INPUT",socket_type="NodeSocketBool")
    for label in OUTPUTS:
        tree.interface.new_socket(name=label,in_out="OUTPUT",socket_type="NodeSocketBool")
    inputs=tree.nodes.new("NodeGroupInput")
    inputs.location=(-760,20)
    out=tree.nodes.new("NodeGroupOutput")
    wires=[inputs.outputs[k] for k in INPUTS]

    def op(kind,a,b,x,y,title):
        node=tree.nodes.new("FunctionNodeBooleanMath")
        node.operation=kind
        node.label=title
        node.location=(x,y)
        node.width=135
        tree.links.new(a,node.inputs[0])
        tree.links.new(b,node.inputs[1])
        return node.outputs[0]

    def parity(mask,x,y):
        src=[w for i,w in enumerate(wires) if mask>>i&1]
        v=src[0]
        for i,s in enumerate(src[1:]):
            v=op("XOR",v,s,x+135*i,y,"XOR · port 34")
        return v
    for i,(l,r) in enumerate(spec["gates"]):
        col=-495+i*470
        a=parity(l,col,200-(i%2)*110)
        b=parity(r,col,-95-(i%2)*120)
        v=op("AND",a,b,col+260,85-(i%2)*100,f"g{i} · port 17")
        wires.append(v)
    for j,m in enumerate(spec["outputs"]):
        tree.links.new(parity(m,1460,200-185*j),out.inputs[OUTPUTS[j]])
    out.location=(2060,15)
    tree.use_fake_user=True
    tree["author"] = "Francisco Angulo de Lafuente | ORCID 0009-0001-1634-7063"
    tree["license"] = "MIT | Preserve copyright and permission notices"
    tree["optical_model"]="Transfer power, threshold and reinjection"
    tree["xor_port"]=34
    tree["and_port"]=17
    return tree


def extract(tree):
    gates=[]
    cache={}
    ins=next(n for n in tree.nodes if n.bl_idname=="NodeGroupInput")
    out=next(n for n in tree.nodes if n.bl_idname=="NodeGroupOutput")
    def form(port):
        node=port.node
        if node==ins:
            return 1<<INPUTS.index(port.name)
        if node.name in cache:
            return cache[node.name]
        if node.bl_idname!="FunctionNodeBooleanMath" or node.operation not in ("AND","XOR"):
            raise ValueError(f"Unsupported node {node.name}")
        a,b=[form(node.inputs[i].links[0].from_socket) for i in (0,1)]
        if node.operation=="XOR":
            value=a^b
        else:
            value=1<<(4+len(gates))
            gates.append([a,b])
        cache[node.name]=value
        return value
    outputs=[form(out.inputs[n].links[0].from_socket) for n in OUTPUTS]
    return {"gates":gates,"outputs":outputs}


def truth(s):
    ys=[]
    for x in range(16):
        z=x
        for i,(a,b) in enumerate(s["gates"]):
            z |= ((a&z).bit_count() & (b&z).bit_count() & 1)<<(4+i)
        ys.append(sum(((z&m).bit_count()&1)<<j for j,m in enumerate(s["outputs"])))
    return ys


def configure_editor(tree):
    for screen in bpy.data.screens:
        if screen.name not in ("Layout","Geometry Nodes"):
            continue
        for area in screen.areas:
            if (area.type=="NODE_EDITOR" and screen.name=="Geometry Nodes") or (area.type=="VIEW_3D" and screen.name=="Layout"):
                area.type="NODE_EDITOR"
                area.ui_type="GeometryNodeTree"
                area.spaces.active.pin=True
                area.spaces.active.node_tree=tree
    text=bpy.data.texts.new("DQI | Read the circuit")
    text.write("The DQI graph computes the GF(8) inverse when the root selector is active.\n")
    text.write("Open Geometry Nodes to inspect the editable Boolean network.\n")
    text.write("Nodes specify the Boolean transfer functions used by the exporter.\n")
    text.write("The native Kickmix tests are recorded in the accompanying evidence.\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--spec",type=Path)
    p.add_argument("--save",type=Path)
    p.add_argument("--export",type=Path,required=True)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.spec:
        spec=next(x for x in json.loads(args.spec.read_text()) if x["AND_budget"]==4)
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete()
        tree=build(spec)
        configure_editor(tree)
        if truth(extract(tree))!=truth(spec):
            raise ValueError("Blender graph changed the synthesized function")
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save.resolve()))
    else:
        tree=bpy.data.node_groups[NAME]
    doc=extract(tree)
    doc["truth"]=truth(doc)
    args.export.write_text(json.dumps(doc,indent=2)+"\n")
