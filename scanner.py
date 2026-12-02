#!/usr/bin/env python3
"""SmartInstaller v0.4 LAB: consultas de leitura a TVs na rede autorizada."""
import ctypes as C
import ipaddress as I
import json
import socket
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def wifi():
    """iOS/Darwin en0; fallback manual se indisponível."""
    if sys.platform != 'darwin' and sys.platform != 'ios':
        return None
    class IfAddr(C.Structure):
        pass
    P = C.POINTER(IfAddr)
    IfAddr._fields_ = [('next', P), ('name', C.c_char_p), ('flags', C.c_uint),
                      ('addr', C.c_void_p), ('mask', C.c_void_p),
                      ('dst', C.c_void_p), ('data', C.c_void_p)]
    try:
        lib = C.CDLL(None)
        lib.getifaddrs.argtypes = [C.POINTER(P)]
        lib.getifaddrs.restype = C.c_int
        lib.freeifaddrs.argtypes = [P]
        lib.freeifaddrs.restype = None
        head = P()
        if lib.getifaddrs(C.byref(head)) != 0:
            return None
        try:
            p = head
            while p:
                x = p.contents
                if x.name == b'en0' and x.flags & 1 and x.addr and x.mask:
                    a = C.string_at(x.addr, 8)
                    if a[1] == socket.AF_INET:
                        return socket.inet_ntoa(a[4:8]), socket.inet_ntoa(C.string_at(x.mask, 8)[4:8])
                p = x.next
        finally:
            lib.freeifaddrs(head)
    except Exception:
        return None


def scope(ip, mask):
    interface = I.IPv4Interface(ip + '/' + mask)
    private = [I.IPv4Network(x) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
    net = interface.network
    if not any(net.subnet_of(x) for x in private):
        raise ValueError('Use uma rede IPv4 privada autorizada.')
    if net.prefixlen < 24:
        net = I.IPv4Network(str(interface.ip) + '/24', strict=False)
    return net, interface.ip


def get(ip, port, path):
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(Request('http://%s:%s%s' % (ip, port, path), headers={'Accept':'application/json, application/xml, text/xml'}), timeout=1.2) as r:
            data = r.read(65537)
            if len(data) <= 65536:
                return data.decode('utf-8', errors='replace')
    except Exception:
        pass
    return ''


def clean(v):
    return ''.join(c for c in str(v or '') if c.isprintable())[:100] or 'Não informado'


def identify(protocol, raw):
    try:
        if protocol == 'Roku ECP':
            if '<!DOCTYPE' in raw.upper() or '<!ENTITY' in raw.upper():
                return None
            root = ET.fromstring(raw)
            if root.tag != 'device-info' or not root.findtext('model-number'):
                return None
            return ('Roku TV / player', clean(root.findtext('model-number')), clean(root.findtext('software-version')), 'Roku OS')
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            return None
        if protocol == 'Samsung API':
            d = obj.get('device', {})
            if not isinstance(d, dict) or not d.get('modelName') or not ('samsung' in str(d.get('manufacturer','')).lower() or d.get('type') == 'Samsung SmartTV'):
                return None
            return ('Samsung', clean(d.get('modelName')), clean(d.get('firmwareVersion')), clean(d.get('OS') or 'Sistema a confirmar'))
        if not (obj.get('model') or obj.get('softwareversion')) or not (obj.get('nettvversion') or obj.get('api_version') or obj.get('featuring') or obj.get('menulanguage')):
            return None
        return ('Philips (API JointSpace)', clean(obj.get('model')), clean(obj.get('softwareversion')), 'NET TV: ' + clean(obj.get('nettvversion')) + ' / sistema a confirmar')
    except (ValueError, TypeError, ET.ParseError):
        return None


PROBES = [('Roku ECP',8060,'/query/device-info'), ('Philips JointSpace',1925,'/6/system'), ('Samsung API',8001,'/api/v2/'), ('Philips JointSpace',1925,'/system')]


def probe(ip):
    for protocol, port, path in PROBES:
        info = identify(protocol, get(ip,port,path))
        if info:
            return (str(ip), protocol, *info)
    return None


def main():
    print('SmartInstaller v0.4 LAB — scanner de TVs (somente leitura)')
    print('Conecte-se ao Wi-Fi autorizado. Não use VPN durante o teste.')
    detected = wifi()
    if detected:
        print('Wi-Fi detectado:', *detected)
    else:
        print('Abra Ajustes > Wi-Fi > (i) para conferir IP e máscara do iPhone.')
    ip = input('IP do iPhone' + (' ['+detected[0]+']' if detected else '') + ': ').strip() or (detected[0] if detected else '')
    mask = input('Máscara' + (' ['+detected[1]+']' if detected else '') + ': ').strip() or (detected[1] if detected else '')
    try:
        net, own = scope(ip,mask)
    except ValueError as e:
        print('Configuração inválida:', e); return
    print('Faixa consultada:', net, '— apenas APIs Roku, Philips e Samsung.')
    if input('Possui autorização para esta faixa? Digite SIM: ').strip().upper() != 'SIM':
        print('Cancelado.'); return
    hosts = [h for h in net.hosts() if h != own]
    found = []
    try:
        with ThreadPoolExecutor(max_workers=12) as pool:
            for i, result in enumerate(pool.map(probe,hosts),1):
                if result:
                    found.append(result)
                    print('\nEncontrado:', ' | '.join(result), flush=True)
                if i % 20 == 0 or i == len(hosts):
                    print('Consultados: %d/%d' % (i,len(hosts)), flush=True)
    except Exception as e:
        print('Falha na execução:', type(e).__name__)
    print('\nDispositivos identificados:', len(found))
    for row in found:
        print(' | '.join(row))
        if 'TPM187L_048.003.098.001' in row:
            print('  Firmware semelhante ao teste 001: sem solução nativa validada; confirmar modelo.')
    print('Ausência de resposta não indica ausência de TV nem incompatibilidade SKY+. Sem instalação automática.')


if __name__ == '__main__':
    main()
