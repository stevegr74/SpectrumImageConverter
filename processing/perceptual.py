"""sRGB/D65 CIELAB and CIEDE2000, implemented from published formulae.

References: https://registry.color.org/rgb-registry/files/sRGB.pdf
https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/ciede2000noteCRNA.pdf
"""
from functools import lru_cache
from math import atan2, cos, degrees, exp, hypot, radians, sin, sqrt


def linear_channel(value):
    value = max(0, min(1, value))
    return value/12.92 if value <= .04045 else ((value+.055)/1.055)**2.4


def srgb_channel(value):
    value = max(0, min(1, value))
    return 12.92*value if value <= .0031308 else 1.055*value**(1/2.4)-.055


@lru_cache(maxsize=65536)
def rgb_to_lab(rgb):
    r, g, b = (linear_channel(v/255) for v in rgb)
    x = (.4124564*r+.3575761*g+.1804375*b)/.95047
    y = .2126729*r+.7151522*g+.0721750*b
    z = (.0193339*r+.1191920*g+.9503041*b)/1.08883
    def f(t):
        return t**(1/3) if t > (6/29)**3 else t/(3*(6/29)**2)+4/29
    fx, fy, fz = f(x), f(y), f(z)
    return (116*fy-16, 500*(fx-fy), 200*(fy-fz))


def lab_squared(a, b):
    return sum((x-y)**2 for x, y in zip(a, b))


def delta_e_2000(first, second):
    l1, a1, b1 = first
    l2, a2, b2 = second
    cbar = (hypot(a1, b1)+hypot(a2, b2))/2
    g = .5*(1-sqrt(cbar**7/(cbar**7+25**7)))
    ap1, ap2 = (1+g)*a1, (1+g)*a2
    c1, c2 = hypot(ap1, b1), hypot(ap2, b2)
    h1 = degrees(atan2(b1, ap1)) % 360 if c1 else 0
    h2 = degrees(atan2(b2, ap2)) % 360 if c2 else 0
    dl, dc = l2-l1, c2-c1
    dh = h2-h1
    if c1*c2 == 0:
        dh = 0
    elif dh > 180:
        dh -= 360
    elif dh < -180:
        dh += 360
    d_h = 2*sqrt(c1*c2)*sin(radians(dh/2))
    lm, cm = (l1+l2)/2, (c1+c2)/2
    if c1*c2 == 0:
        hm = h1+h2
    elif abs(h1-h2) <= 180:
        hm = (h1+h2)/2
    elif h1+h2 < 360:
        hm = (h1+h2+360)/2
    else:
        hm = (h1+h2-360)/2
    t = (1-.17*cos(radians(hm-30))+.24*cos(radians(2*hm))
         +.32*cos(radians(3*hm+6))-.20*cos(radians(4*hm-63)))
    sl = 1+.015*(lm-50)**2/sqrt(20+(lm-50)**2)
    sc, sh = 1+.045*cm, 1+.015*cm*t
    rt = -2*sqrt(cm**7/(cm**7+25**7))*sin(radians(60*exp(-((hm-275)/25)**2)))
    vl, vc, vh = dl/sl, dc/sc, d_h/sh
    return sqrt(max(0, vl*vl+vc*vc+vh*vh+rt*vc*vh))
