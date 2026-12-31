import math
import re
import build123d as cad


def number(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"尺寸超限，要求 {low} … {high}")
    return value


def profile(path, radius=0):
    if not 6 <= len(path) <= 4096:
        raise ValueError("板框长度无效")
    def point(index):
        if index+1 >= len(path):
            raise ValueError("坐标不完整")
        return tuple(round(number(value, -1e6, 1e6)*.0254, 6) for value in path[index:index+2])
    start = previous = point(0)
    edges, arcs = [], []
    index = 2
    while index < len(path):
        token = path[index]
        angle = None
        if token == "ARC":
            angle = number(path[index+1], -359.999, 359.999)
            if abs(angle) < .0001:
                raise ValueError("圆弧扫角退化")
            index += 2
        elif token == "L":
            index += 1
        end = point(index)
        index += 2
        if index == len(path) and math.dist(start, end) < 1e-5:
            end = start
        if math.dist(previous, end) < .0001:
            raise ValueError("板框含零长段")
        if angle:
            delta_x, delta_y = (right-left for left, right in zip(previous, end))
            scale = math.tan(math.radians(angle)/4)
            mid = (previous[0]+(delta_x+delta_y*scale)/2, previous[1]+(delta_y-delta_x*scale)/2)
            edge = cad.Edge.make_three_point_arc(previous, mid, end)
            arcs.append((angle, edge.radius))
        else:
            edge = cad.Edge.make_line(previous, end)
        edges.append(edge)
        previous = end
    if previous != start:
        raise ValueError("板框未闭合")
    face = cad.Face(cad.Wire(edges))
    if radius:
        face = face.fillet_2d(radius, face.vertices())
    if not face.is_valid or face.area <= 0:
        raise ValueError("板框自交或退化")
    sign = math.copysign(1, cad.Face(cad.Wire(edges)).normal_at().Z)
    minimum = min((rad for angle, rad in arcs if sign*angle < 0), default=math.inf)
    return dict(face=face, size=list(face.bounding_box().size)[:2], arcs=4 if radius else len(arcs),
                concave=minimum)


def offset(board, distance):
    face = board["face"]
    if distance >= board["concave"]-1e-5:
        raise ValueError("偏移达到凹弧半径，减小间隙或壁厚")
    try:
        wire = face.outer_wire().offset_2d(distance)
        expanded = cad.Face(wire)
        if (not expanded.is_valid or expanded.area <= face.area or
                len(wire.edges()) < len(face.edges()) or
                face.outer_wire().distance_to(wire) < distance-.001):
            raise ValueError()
        return expanded
    except Exception as error:
        raise ValueError("轮廓偏移退化或分裂，请减小偏移") from error


def lift(section, low, high):
    return cad.Pos(0, 0, low)*cad.extrude(section, amount=high-low, dir=(0, 0, 1))


def post(center, diameter, low, high):
    return cad.Pos(*center)*lift(cad.Circle(diameter/2), low, high)


def checked(shape):
    if not shape.is_valid or len(shape.solids()) != 1 or shape.volume <= 0:
        raise ValueError("实体退化或分裂，检查开孔和壁厚")
    return shape


def pcb(board):
    thick = number(board["thickness"], .1, 10)
    plate = lift(board["face"], 0, thick)
    holes = board["holes"]
    if not 0 < len(holes) <= 64:
        raise ValueError("本工作台需要 1–64 个圆形 NPTH 安装孔")
    tools = [post(hole["xy"], hole["diameter"], -1, thick+1) for hole in holes]
    result = checked(plate.cut(*tools))
    if abs(plate.volume-result.volume-sum(math.pi*(hole["diameter"]/2)**2*thick for hole in holes)) > .001:
        raise ValueError("安装孔重叠或超出实际轮廓")
    return result


def switches(board):
    return {key: component["xy"] for key, component in board["components"].items()
            if re.fullmatch("SW[0-9]+", key) and component["layer"] == 1}


def default_params(board):
    components = board["components"]
    usb = components.get("U1", dict(xy=[0, 0]))
    slider = components.get("S1", dict(xy=[0, 0]))
    return dict(wall=2, gap=.7, floorGap=.8, top=6.5, key=10, screw=2,
                usb=False, axis="+Y", center=round(usb["xy"][0], 3), level=-6.6, width=16.5, height=10,
                slot=False, sx=round(slider["xy"][0], 3), sy=round(slider["xy"][1], 3),
                travel=2, direction="X", length=3.6, breadth=3.2)


def housing(board, electronics, params):
    wall = number(params["wall"], 1, 8)
    gap = number(params["gap"], .1, 8)
    screw = params["screw"]
    holes = board["holes"]
    if screw not in (2, 2.5) or any(hole["diameter"] < screw+.1 for hole in holes):
        raise ValueError(f"M{screw} 与板孔不匹配，需至少 0.1 mm 直径余量")
    outside, inside = offset(board, gap+wall), offset(board, gap)
    floor = min([-3]+[shape.bounding_box().min.Z for shape in electronics.values()])-number(params["floorGap"], .2, 15)
    seat = board["thickness"]
    top = number(params["top"], seat+1, 50)
    seam = (top+seat)/2
    bottom = lift(outside, floor-wall, seam).cut(lift(inside, floor, seam+1))
    lid = lift(outside, seam, top+wall).cut(lift(inside, seam-1, top))
    points = [hole["xy"] for hole in holes]
    diameter = screw+4
    for center in points:
        if inside.outer_wire().distance_to(cad.Vertex(*center, 0)) < diameter/2+.1:
            raise ValueError("安装柱过于靠近实际内壁")
    bottom = bottom.fuse(*(post(center, diameter, floor-.2, 0) for center in points))
    lid = lid.fuse(*(post(center, diameter, seat, top+.2) for center in points))
    base_tools = [post(center, screw+.5, floor-wall-1, 1) for center in points]
    lid_tools = [post(center, screw*.85, seat-1, top+.3) for center in points]
    openings = []
    for key, center in switches(board).items():
        openings.append((key, cad.Pos(*center)*cad.Circle(number(params["key"], 2, 30)/2)))
    if params["slot"]:
        if params["direction"] not in ("X", "Y"):
            raise ValueError("请选择拨动轴")
        length = number(params["length"], 1, 30)+number(params["travel"], .1, 20)
        openings.append(("S1", cad.Pos(params["sx"], params["sy"])*cad.Rectangle(
            length, number(params["breadth"], 1, 30), rotation=90 if params["direction"] == "Y" else 0)))
    for label, opening in openings:
        if abs(opening.area-sum(piece.area for piece in opening.intersect(inside))) > .001:
            raise ValueError(label+" 超出实际腔体轮廓")
        if any(opening.distance_to(cad.Vertex(*center, 0)) < diameter/2+.2 for center in points):
            raise ValueError(label+" 与安装柱冲突")
        lid_tools.append(lift(opening, seam-1, top+wall+1))
    if params["usb"]:
        axis = params["axis"]
        if axis not in ("+Y", "-Y", "+X", "-X"):
            raise ValueError("请选择 USB 插入侧")
        limits = board["face"].bounding_box()
        sign = 1 if axis[0] == "+" else -1
        along = 1 if axis[1] == "Y" else 0
        edge = list(limits.max if sign == 1 else limits.min)[along]
        coords = [params["center"]]*2
        coords[along] = edge+sign*(gap+wall)/2
        size = [number(params["width"], 3, 50)]*2
        size[along] = gap+wall+6
        height = number(params["height"], 1, 30)
        tool = cad.Pos(*coords, params["level"])*cad.Box(*size, height)
        if (tool.bounding_box().min.Z <= floor or tool.bounding_box().max.Z >= top or
                not any(part.volume > .001 for part in bottom.intersect(tool))):
            raise ValueError("USB 开口未对准下壳侧壁或越过顶底面")
        base_tools.append(tool)
        lid_tools.append(tool)
    return {"Base": checked(bottom.cut(*base_tools)), "Lid": checked(lid.cut(*lid_tools))}, round(-floor, 3)
