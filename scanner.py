#!/usr/bin/env python3
"""SmartInstaller v0.14 LAB: consultas de leitura a TVs na rede autorizada."""
import ctypes as C
import ipaddress as I
import json
import socket
import sys
import argparse
import contextlib
from pathlib import Path
from datetime import datetime
import time
import struct
import errno
import os
import csv
from collections import Counter
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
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


def error_kind(exc):
    reason = getattr(exc, 'reason', exc)
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return 'timeout'
    if isinstance(reason, ConnectionRefusedError) or getattr(reason, 'errno', None) == errno.ECONNREFUSED:
        return 'recusada'
    if isinstance(reason, PermissionError) or getattr(reason, 'errno', None) in (errno.EPERM, errno.EACCES):
        return 'permissao'
    number = getattr(reason, 'errno', None)
    if isinstance(number, int):
        return 'errno_%s_%s' % (number, errno.errorcode.get(number, 'DESCONHECIDO'))
    return 'erro_' + type(reason).__name__


def get(ip, port, path):
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(Request('http://%s:%s%s' % (ip, port, path), headers={'Accept':'application/json, application/xml, text/xml'}), timeout=1.2) as r:
            data = r.read(65537)
            if len(data) <= 65536:
                return data.decode('utf-8', errors='replace'), 'HTTP_' + str(r.status)
            return '', 'HTTP_resposta_grande'
    except HTTPError as e:
        return '', 'HTTP_' + str(e.code)
    except Exception as e:
        return '', error_kind(e)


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


PROBES = [('Philips JointSpace',1925,'/6/system'), ('Samsung API',8001,'/api/v2/'), ('Philips JointSpace',1925,'/system')]


# Consultas UDP de descoberta, sem autenticação ou alterações no equipamento.
SERVICES = ('_googlecast._tcp.local', '_androidtvremote2._tcp.local',
            '_androidtvremote._tcp.local', '_airplay._tcp.local',
            '_mediaremotetv._tcp.local', '_roku._tcp.local',
            '_adb._tcp.local', '_adb-tls-connect._tcp.local')
CASE_SEMP = 'L43S3900FS'
CASE_PHILIPS = 'TPM187L_048.003.098.001'


def dns_name(name):
    return b''.join(bytes([len(x)]) + x.encode('ascii') for x in name.split('.')) + b'\0'


def dns_query(name, ident):
    return struct.pack('!6H', ident, 0, 1, 0, 0, 0) + dns_name(name) + struct.pack('!HH', 12, 1)


def read_dns_name(data, pos):
    labels, seen, end = [], set(), None
    while True:
        if pos >= len(data) or pos in seen or len(seen) > 128:
            raise ValueError('Nome DNS inválido')
        seen.add(pos)
        size = data[pos]
        if size & 0xc0 == 0xc0:
            if pos + 1 >= len(data):
                raise ValueError('Ponteiro DNS incompleto')
            if end is None:
                end = pos + 2
            pos = ((size & 63) << 8) | data[pos + 1]
        elif size == 0:
            return '.'.join(labels).lower(), end if end is not None else pos + 1
        else:
            if size > 63 or pos + size + 1 > len(data):
                raise ValueError('Rótulo DNS inválido')
            labels.append(data[pos+1:pos+1+size].decode('ascii', 'replace'))
            pos += size + 1


def mdns_service(data, queries):
    try:
        ident, flags, qd, an, ns, ar = struct.unpack_from('!6H', data)
        service = queries.get(ident)
        if not service or not flags & 0x8000 or flags & 0x000f or qd != 1 or not an or an > 100:
            return None
        name, pos = read_dns_name(data, 12)
        if name != service or struct.unpack_from('!HH', data, pos) != (12, 1):
            return None
        pos += 4
        for _ in range(an):
            name, pos = read_dns_name(data, pos)
            typ, cls, ttl, length = struct.unpack_from('!HHIH', data, pos)
            pos += 10
            if pos + length > len(data):
                return None
            if name == service and typ == 12 and cls & 0x7fff == 1 and ttl:
                target, end = read_dns_name(data, pos)
                if end <= pos + length and target.endswith('.' + service):
                    return service
            pos += length
    except (ValueError, struct.error, UnicodeError):
        pass
    return None


def ssdp_location(data, sender, net):
    try:
        lines = data.decode('iso-8859-1').splitlines()
        if not lines or not lines[0].startswith('HTTP/1.1 200'):
            return None
        headers = {}
        for line in lines[1:]:
            if ':' in line:
                k, v = line.split(':', 1)
                headers[k.lower().strip()] = v.strip()
        # Roku anuncia ECP por SSDP; não enviar comandos ECP de terceiros.
        if headers.get('st','').lower() == 'roku:ecp' and I.IPv4Address(sender) in net:
            return 0, 'roku:ecp'
        u = urlsplit(headers.get('location', ''))
        # Não seguir URLs externas, redirecionamentos ou outro equipamento.
        if u.scheme != 'http' or u.hostname != sender or u.username or u.password or u.fragment or I.IPv4Address(sender) not in net:
            return None
        port = u.port or 80
        if not 1 <= port <= 65535 or port == 8060 or len(u.path + u.query) > 1024:
            return None
        return port, (u.path or '/') + ('?' + u.query if u.query else '')
    except (ValueError, UnicodeError):
        return None


def multicast(net, own, mode):
    hits, stats = {}, Counter()
    group, port = ('239.255.255.250', 1900) if mode == 'SSDP' else ('224.0.0.251', 5353)
    queries = {100+i: name for i, name in enumerate(SERVICES)}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind((str(own), 0))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(str(own)))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1 if mode == 'SSDP' else 255)
            if mode == 'SSDP':
                for target in ('ssdp:all', 'urn:schemas-upnp-org:device:MediaRenderer:1', 'urn:dial-multiscreen-org:service:dial:1', 'roku:ecp'):
                    msg = 'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: ' + target + '\r\n\r\n'
                    s.sendto(msg.encode('ascii'), (group, port))
            else:
                for ident, name in queries.items():
                    s.sendto(dns_query(name, ident), (group, port))
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                s.settimeout(max(.01, deadline - time.monotonic()))
                try:
                    data, addr = s.recvfrom(16384)
                except socket.timeout:
                    break
                ip = addr[0]
                if I.IPv4Address(ip) not in net or ip == str(own):
                    continue
                if mode == 'SSDP':
                    loc = ssdp_location(data, ip, net)
                    if loc:
                        hits.setdefault(ip, set()).add(loc)
                elif addr[1] == 5353:
                    service = mdns_service(data, queries)
                    if service:
                        hits.setdefault(ip, set()).add(service)
        stats['respondentes'] = len(hits)
    except OSError as e:
        stats[error_kind(e)] += 1
    return hits, stats


def upnp_info(raw):
    if not raw or '<!DOCTYPE' in raw.upper() or '<!ENTITY' in raw.upper():
        return None
    try:
        root = ET.fromstring(raw)
        for node in root.iter():
            if node.tag.rsplit('}', 1)[-1] != 'device':
                continue
            fields = {el.tag.rsplit('}',1)[-1]: el.text or '' for el in node}
            model = fields.get('modelNumber') or fields.get('modelName')
            maker = fields.get('manufacturer')
            if maker or model:
                yield (clean(maker), clean(model), clean(fields.get('deviceType')))
    except ET.ParseError:
        return


def compatibility(brand, model, version, platform):
    if model.upper() == CASE_SEMP and any(x in brand.lower() for x in ('semp','tcl')):
        return 'Caso 003: sem instalação de novos apps suportada; indicar TV Box oficialmente compatível com SKY+.'
    if version.upper() == CASE_PHILIPS and 'philips' in brand.lower():
        return 'Caso 001: firmware semelhante; sem solução nativa validada naquele teste. Confirmar modelo.'
    if 'roku' in platform.lower():
        return 'Roku: verificar SKY+ na loja oficial e testar reprodução. Caso 002 valida descoberta, não compatibilidade.'
    return 'Compatibilidade não determinada; confirmar plataforma, loja oficial e reprodução.'


def icmp_checksum(data):
    if len(data) % 2:
        data += b'\0'
    total = sum(struct.unpack('!%dH' % (len(data)//2), data))
    while total >> 16:
        total = (total & 0xffff) + (total >> 16)
    return (~total) & 0xffff


def echo_matches(data, token, seq):
    # Darwin pode entregar o cabeçalho IPv4; outros sistemas podem omiti-lo.
    if data and data[0] >> 4 == 4:
        offset = (data[0] & 15) * 4
        if offset < 20 or len(data) < offset + 8:
            return False
        data = data[offset:]
    if len(data) < 8:
        return False
    kind, code, _, _, received_seq = struct.unpack_from('!BBHHH', data)
    # Alguns kernels reescrevem o identificador; validar origem, sequência e nonce.
    return kind == 0 and code == 0 and received_seq == seq and data[8:] == token


def icmp_echo(ip, own=None, timeout=0.8):
    ip = str(ip)
    token = b'SI08' + os.urandom(16)
    seq = 1
    header = struct.pack('!BBHHH', 8, 0, 0, 0, seq)
    packet = struct.pack('!BBHHH', 8, 0, icmp_checksum(header + token), 0, seq) + token
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP) as sock:
            if own is not None:
                sock.bind((str(own), 0))
            sock.settimeout(timeout)
            start = time.monotonic()
            sock.sendto(packet, (ip, 0))
            deadline = start + timeout
            while time.monotonic() < deadline:
                sock.settimeout(max(.001, deadline - time.monotonic()))
                data, addr = sock.recvfrom(2048)
                if addr[0] == ip and echo_matches(data, token, seq):
                    return 'respondeu', (time.monotonic()-start)*1000
            return 'timeout', None
    except OSError as exc:
        return error_kind(exc), None


def ptr_answers(data, ident, question):
    """Parse bounded legacy-unicast DNS/mDNS PTR answers, not arbitrary strings."""
    try:
        rxid, flags, qd, an, ns, ar = struct.unpack_from('!6H', data)
        if rxid != ident or not flags & 0x8000 or flags & 0x020f or qd != 1 or an > 64:
            return []
        name, pos = read_dns_name(data, 12)
        if name != question or struct.unpack_from('!HH', data, pos) != (12, 1):
            return []
        pos += 4
        out = []
        for _ in range(an):
            owner, pos = read_dns_name(data, pos)
            typ, cls, ttl, size = struct.unpack_from('!HHIH', data, pos)
            pos += 10
            if pos + size > len(data):
                return []
            if owner == question and typ == 12 and cls & 0x7fff == 1 and ttl:
                value, end = read_dns_name(data, pos)
                if end == pos + size and value and len(value) <= 253:
                    out.append(clean(value))
            pos += size
        return sorted(set(out))
    except (ValueError, struct.error, UnicodeError):
        return []


def local_ptr(ip, own, server=None):
    # Default: send only to the responding host, never public DNS.
    question = I.IPv4Address(ip).reverse_pointer
    ident = int.from_bytes(os.urandom(2), 'big')
    destination = str(server or ip)
    port = 53 if server else 5353
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((str(own), 0))
            sock.connect((destination, port))
            sock.settimeout(0.65)
            query = dns_query(question, ident)
            if server:
                query = query[:2] + b'\x01\x00' + query[4:]
            sock.send(query)
            names = ptr_answers(sock.recv(4096), ident, question)
            return names, 'respondeu' if names else 'sem_PTR'
    except OSError as exc:
        return [], error_kind(exc)


def hostname_hints(names):
    # Names may be user-configured: never treat these as confirmed identity.
    import re
    known = ('aiwa', 'philips', 'samsung', 'roku', 'semp', 'tcl', 'philco', 'aoc', 'hisense', 'lg')
    found = []
    for name in names:
        for brand in known:
            if re.search(r'(?:^|[^a-z0-9])' + brand + r'(?:$|[^a-z])', name.lower()):
                found.append(brand.upper())
    return sorted(set(found))


def classify(identities, evidence, names):
    hints = hostname_hints(names)
    if any('roku' in row[1].lower() or 'roku' in row[4].lower() for row in identities):
        return 'Roku detectado por anúncio de rede — TV ou player a confirmar'
    if identities:
        return 'Identidade anunciada por protocolo: ' + identities[0][1] + ' / ' + identities[0][2] + ' (confirmar tipo/modelo)'
    if any('Somente inventário' in x for x in evidence):
        return 'Somente inventário DHCP — atividade e identidade não confirmadas'
    if any('Serviço Roku anunciado' in x or '_roku._tcp.local' in x for x in evidence):
        return 'Roku provável — serviço mDNS anunciado; confirmar tipo e modelo'
    if any('TCP 8060 aberto' in x for x in evidence):
        return 'Possível Roku — porta 8060 aberta; confirmação necessária'
    if any('Candidato Android' in x or 'Possível ADB' in x or '_androidtvremote' in x or '_adb.' in x or '_adb-tls-connect.' in x for x in evidence):
        return 'Candidato Android / box — não confirmado'
    if any('Google Cast' in x or '_googlecast.' in x or '_airplay.' in x for x in evidence):
        return 'Receptor multimídia possível — não confirmado'
    if any('possível LG webOS' in x for x in evidence):
        return 'Possível LG webOS — indício por porta TCP; confirmar modelo'
    if any(n.lower().rstrip('.') == 'android.local' or n.lower().startswith('android-') for n in names):
        return 'Possível Android — hostname genérico; pode ser celular, TV ou box'
    if any('possível serviço SMB' in x for x in evidence):
        return 'Possível computador ou servidor SMB — sistema não confirmado'
    if hints:
        return 'Fabricante sugerido pelo hostname: ' + ', '.join(hints) + ' (não confirmado)'
    return 'Host sem identidade — tipo desconhecido'


def ssdp_unicast(ip, own, net):
    """Standard UPnP unicast discovery, only for already responding LAN hosts."""
    hits, states = set(), Counter()
    targets = ('roku:ecp', 'upnp:rootdevice', 'urn:dial-multiscreen-org:service:dial:1',
               'urn:schemas-upnp-org:device:MediaRenderer:1')
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((str(own), 0))
            for st in targets:
                msg = 'M-SEARCH * HTTP/1.1\r\nHOST: %s:1900\r\nMAN: "ssdp:discover"\r\nST: %s\r\n\r\n' % (ip,st)
                sock.sendto(msg.encode('ascii'), (str(ip),1900))
            deadline = time.monotonic() + 1.5
            while time.monotonic() < deadline and len(hits) < 8:
                sock.settimeout(max(.001, deadline-time.monotonic()))
                try:
                    data, sender = sock.recvfrom(8192)
                except socket.timeout:
                    break
                if sender[0] != str(ip):
                    continue
                loc = ssdp_location(data,str(ip),net)
                if loc:
                    hits.add(loc)
        states['ssdp_unicast_respondeu' if hits else 'ssdp_unicast_sem_resposta'] += 1
    except OSError as exc:
        states['ssdp_unicast_'+error_kind(exc)] += 1
    return hits, states


def direct_services(ip, own):
    """Query service types by unicast; record types, not personal instance names."""
    found, stats = set(), Counter()
    queries = {100+i: service for i,service in enumerate(SERVICES)}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((str(own),0))
            sock.connect((str(ip),5353))
            for ident, service in queries.items():
                sock.send(dns_query(service,ident))
            deadline = time.monotonic()+1.1
            while time.monotonic() < deadline:
                sock.settimeout(max(.001,deadline-time.monotonic()))
                try:
                    data = sock.recv(8192)
                except socket.timeout:
                    break
                service = mdns_service(data,queries)
                if service:
                    found.add(service)
        stats['mdns_servicos_respondeu' if found else 'mdns_servicos_sem_resposta'] += 1
    except OSError as exc:
        stats['mdns_servicos_'+error_kind(exc)] += 1
    return found, stats


def recover_host(ip, own):
    """Recover silent hosts via spaced ICMP or direct read-only service queries."""
    ip = str(ip)
    stats, evidence = Counter(), set()
    # Two additional attempts after the initial scan, without a TCP burst.
    for attempt in (2, 3):
        status, rtt = icmp_echo(ip, own, timeout=1.3)
        stats['icmp_retry_'+status] += 1
        if rtt is not None:
            stats['icmp_respondeu'] += 1
            evidence.add('ICMP respondeu na tentativa %d (%.1f ms) — host ativo, tipo a confirmar' % (attempt,rtt))
            break
        if attempt == 2:
            time.sleep(.18)
    # Do not require ICMP success to query local service advertisements.
    services, counts = direct_services(ip,own)
    stats.update(counts)
    for service in services:
        evidence.add('mDNS unicast '+service)
    if services:
        stats['recuperacao_mdns_respondeu'] += 1
    if not evidence:
        names, state = local_ptr(ip,own)
        stats['recuperacao_ptr_'+state] += 1
        if names:
            evidence.add('PTR mDNS unicast respondeu — nome de rede anunciado')
    if evidence:
        stats['hosts_recuperados'] += 1
    return ip, [], sorted(evidence), stats


def refine_identity(ip, own, net, identities, evidence):
    ids, ev, stats = list(identities), set(evidence), Counter()
    locations, s = ssdp_unicast(ip,own,net)
    stats.update(s)
    services = {x[len('mDNS unicast '):] for x in ev if x.startswith('mDNS unicast ') and x[len('mDNS unicast '):] in SERVICES}
    if not services:
        services, s = direct_services(ip,own)
        stats.update(s)
    if locations:
        ev.add('SSDP unicast respondeu')
    for service in services:
        ev.add('mDNS unicast '+service)
    if (0,'roku:ecp') in locations:
        if not any('roku' in row[3].lower() or 'roku' in row[4].lower() for row in ids):
            ids.append(('SSDP unicast','Roku','Não informado','Não informado','Roku OS (anunciado)'))
    elif '_roku._tcp.local' in services:
        ev.add('Serviço Roku anunciado por mDNS')
    for port,path in sorted(locations)[:8]:
        if not port:
            continue
        body,status = get(ip,port,path)
        stats['ssdp_unicast_desc_'+status] += 1
        for maker,model,kind in upnp_info(body) or ():
            row = ('UPnP unicast',maker,model,'Não informado',kind)
            if row not in ids:
                ids.append(row)
    # Only a TCP handshake, no ECP command or HTTP request to port 8060.
    try:
        with socket.create_connection((ip,8060),timeout=.8,source_address=(str(own),0)):
            ev.add('TCP 8060 aberto — possível Roku; não confirma identidade')
            stats['roku_porta_aberta'] += 1
    except OSError as exc:
        stats['roku_porta_'+error_kind(exc)] += 1
    extra,counts=extra_service_hints(ip,own)
    ev.update(extra)
    stats.update(counts)
    return ids, sorted(ev), stats


def netbios_names(data, ident):
    try:
        rxid, flags, qd, an, ns, ar = struct.unpack_from('!6H',data)
        if rxid != ident or not flags & 0x8000 or flags & 0x020f or qd > 1 or an > 32:
            return []
        pos = 12
        for _ in range(qd):
            _, pos = read_dns_name(data,pos)
            pos += 4
        out = []
        for _ in range(an):
            _, pos = read_dns_name(data,pos)
            typ, cls, ttl, size = struct.unpack_from('!HHIH',data,pos)
            pos += 10
            if pos+size > len(data):
                return []
            if typ == 0x21 and cls == 1 and size:
                count = data[pos]
                if 1+18*count > size:
                    return []
                for i in range(count):
                    at = pos+1+18*i
                    suffix = data[at+15]
                    bits = struct.unpack_from('!H',data,at+16)[0]
                    name = data[at:at+15].decode('ascii','ignore').strip()
                    # Individual active workstation/server names only, no group/user names.
                    if suffix in (0,0x20) and not bits & 0x8000 and bits & 0x0400 and name and name.isprintable():
                        out.append(clean(name))
            pos += size
        return sorted(set(out))
    except (ValueError,struct.error,UnicodeError,IndexError):
        return []


def netbios_query(ip,own):
    ident = int.from_bytes(os.urandom(2),'big')
    raw = b'*'+b'\0'*15
    encoded = bytes(v for x in raw for v in (65+(x>>4),65+(x&15)))
    packet = struct.pack('!6H',ident,0,1,0,0,0)+b'\x20'+encoded+b'\0'+struct.pack('!HH',0x21,1)
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.bind((str(own),0))
            sock.connect((str(ip),137))
            sock.settimeout(.7)
            sock.send(packet)
            names = netbios_names(sock.recv(4096),ident)
            return names, 'respondeu' if names else 'sem_nome'
    except OSError as exc:
        return [],error_kind(exc)


def mac_prefix(mac):
    import re
    value = re.sub(r'[:-]','',str(mac or '')).upper()
    if not re.fullmatch(r'[0-9A-F]{12}',value) or int(value[:2],16)&3 or value == '000000000000':
        return None
    return value


def read_oui(path):
    """Optional official IEEE CSV, MA-L/MA-M/MA-S; no internet lookup."""
    if not path:
        return {}
    with open(path,encoding='utf-8-sig',newline='') as f:
        rows=csv.DictReader(f)
        if not {'Assignment','Organization Name'}.issubset(rows.fieldnames or []):
            raise ValueError('CSV IEEE deve conter Assignment e Organization Name.')
        out={}
        for row in rows:
            prefix=(row.get('Assignment') or '').strip().upper()
            if len(prefix) in (6,7,9) and all(x in '0123456789ABCDEF' for x in prefix):
                out[prefix]=clean(row.get('Organization Name'))
        return out


def oui_vendor(mac,registry):
    key=mac_prefix(mac)
    if key:
        for n in (9,7,6):
            if key[:n] in registry:
                return registry[key[:n]]
    return None


def read_inventory(path,net,own,registry):
    """User-provided authorized DHCP/client list. Never log or export full MAC."""
    if not path:
        return {}
    if Path(path).stat().st_size > 2*1024*1024:
        raise ValueError('Inventário excede 2 MB.')
    out={}
    with open(path,encoding='utf-8-sig',newline='') as f:
        rows=csv.DictReader(f)
        if 'ip' not in (rows.fieldnames or []):
            raise ValueError('CSV de inventário exige coluna ip; opcionais hostname,mac,vendor.')
        for row in rows:
            try:
                ip=I.IPv4Address((row.get('ip') or '').strip())
            except ValueError:
                continue
            if ip not in net or ip in (own,net.network_address,net.broadcast_address):
                continue
            name=clean(row.get('hostname')) if row.get('hostname') else ''
            mac=row.get('mac') or ''
            vendor=oui_vendor(mac,registry)
            declared=clean(row.get('vendor')) if row.get('vendor') else ''
            ev=['Inventário do roteador informado pelo técnico — presença atual não garantida']
            if vendor:
                ev.append('OUI da interface: '+vendor+' — fabricante do aparelho não confirmado')
            elif mac and not mac_prefix(mac):
                ev.append('MAC local/aleatório ou inválido — OUI não atribuído')
            if declared:
                ev.append('Fabricante informado no inventário: '+declared+' — não confirmado')
            out[str(ip)]=([name] if name else [],ev)
    return out


def extra_service_hints(ip,own):
    evidence,stats=[],Counter()
    for port in (3000,3001,445):
        try:
            with socket.create_connection((ip,port),timeout=.65,source_address=(str(own),0)):
                if port in (3000,3001):
                    evidence.append('TCP %d aberto — possível LG webOS; não confirma fabricante'%port)
                else:
                    evidence.append('TCP 445 aberto — possível serviço SMB, não confirma Windows')
                stats['extra_tcp_aberto']+=1
        except OSError as exc:
            stats['extra_tcp_'+error_kind(exc)]+=1
    return evidence,stats


def enrich(ip, own, server):
    names, status = local_ptr(ip, own)
    statuses = {'mdns_unicast': status}
    if server and not names:
        names, status = local_ptr(ip, own, server)
        statuses['dns_local'] = status
    nb_names, status = netbios_query(ip, own)
    statuses['netbios'] = status
    return sorted(set(names+nb_names)), statuses


def export_results(results, metadata):
    devices = []
    for ip, identities, evidence, names in results:
        devices.append({'ip':ip, 'identities':[dict(zip(('protocol','brand','model','version','platform'), row), diagnosis=compatibility(*row[1:])) for row in identities],
                        'evidence':evidence, 'hostnames':names, 'classification':classify(identities,evidence,names)})
    return dict(metadata, schema='smartinstaller.scan.v1', version='0.14', devices=devices)


def probe(ip, locations=(), services=(), own=None, detailed=False):
    ip = str(ip)
    stats, evidence, identities = Counter(), set(), []
    ping_status, rtt = icmp_echo(ip, own)
    stats['icmp_' + ping_status] += 1
    if rtt is not None:
        evidence.add('ICMP respondeu (%.1f ms) — host ativo, tipo a confirmar' % rtt)
    if detailed:
        print('ICMP', ip, ping_status, flush=True)
    if locations:
        evidence.add('SSDP')
    for service in services:
        evidence.add('mDNS ' + service)
    if (0, 'roku:ecp') in locations:
        return ip, [('SSDP', 'Roku (anúncio)', 'Não informado', 'Não informado', 'Roku OS (indício)')], sorted(evidence), stats
    if any(s.startswith(('_adb.', '_adb-tls-connect.', '_androidtvremote')) for s in services):
        evidence.add('Candidato Android/Android TV; confirmar por ADB já autorizado no computador')
    if '_googlecast._tcp.local' in services:
        evidence.add('Google Cast anunciado; pode ser TV, box ou outro receptor')
    for protocol, port, path in PROBES:
        body, status = get(ip, port, path)
        stats[status] += 1
        if detailed:
            print('API', protocol, port, path, status, flush=True)
        if status.startswith('HTTP_'):
            evidence.add('%s %s' % (protocol, status))
        elif status == 'recusada':
            pass  # Recusa isolada não é identidade nem prova suficiente de host ativo.
        info = identify(protocol, body)
        if info:
            identities.append((protocol, *info))
            break
        elif body:
            stats['resposta_nao_reconhecida'] += 1
    for port, path in sorted(locations)[:3]:
        body, status = get(ip, port, path)
        stats['SSDP_' + status] += 1
        for maker, model, kind in upnp_info(body) or ():
            identities.append(('UPnP', maker, model, 'Não informado', kind))
    # Conexão TCP apenas, sem enviar payload, para serviços comuns.
    if not identities:
        for port in (80, 443, 8008, 8009, 5555):
            try:
                with socket.create_connection((ip, port), timeout=.65):
                    evidence.add('TCP %s aberto' % port)
                    stats['tcp_aberto'] += 1
                    if detailed:
                        print('TCP', port, 'aberto', flush=True)
                    if port == 5555:
                        evidence.add('Possível ADB legado; porta aberta não confirma Android. Nenhuma conexão de depuração iniciada.')
            except OSError as exc:
                status = error_kind(exc)
                stats['tcp_' + status] += 1
                if detailed:
                    print('TCP', port, status, flush=True)
                # Recusas ficam somente no resumo, não na lista de identificações.
    return ip, identities, sorted(evidence), stats


class Tee:
    def __init__(self, console, report):
        self.console, self.report = console, report

    def write(self, text):
        self.console.write(text)
        self.report.write(text)
        return len(text)

    def flush(self):
        self.console.flush()
        self.report.flush()


def main():
    parser = argparse.ArgumentParser(description='SmartInstaller: descoberta na rede privada autorizada')
    parser.add_argument('--version', action='version', version='SmartInstaller v0.14 LAB')
    parser.add_argument('--target', help='Consultar somente um IPv4 da faixa autorizada')
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--shortcut-authorized', action='store_true', help='Modo Atalhos: executar somente apos confirmacao explicita da rede pelo tecnico')
    parser.add_argument('--dns-server', help='DNS local autorizado na mesma faixa (opcional; pode encaminhar PTR)')
    parser.add_argument('--inventory', help='CSV autorizado do roteador: ip,hostname,mac,vendor')
    parser.add_argument('--oui', help='CSV IEEE local para cruzamento de MAC do inventário')
    parser.add_argument('--report', action='store_true', help='Salvar relatorio local sobrescrevendo o anterior')
    args = parser.parse_args()
    if args.self_test:
        return execute(args)
    if args.report:
        path = Path(__file__).resolve().with_name('smartinstaller-report.txt')
        # Never let a canceled or failed scan appear to be a fresh JSON result.
        path.with_name('smartinstaller-results.json').unlink(missing_ok=True)
        with path.open('w', encoding='utf-8') as report:
            report.write('SmartInstaller — relatorio local | ' + datetime.now().isoformat(timespec='seconds') + '\n')
            with contextlib.redirect_stdout(Tee(sys.stdout, report)):
                return execute(args)
    return execute(args)


def execute(args):
    if args.self_test:
        assert compatibility('SEMP TCL', CASE_SEMP, '000048', '').startswith('Caso 003')
        assert compatibility('Philips', '', CASE_PHILIPS, '').startswith('Caso 001')
        assert dns_query('_googlecast._tcp.local', 100).startswith(struct.pack('!H',100))
        net = I.IPv4Network('192.168.1.0/24')
        assert ssdp_location(b'HTTP/1.1 200 OK\r\nST: roku:ecp\r\n\r\n','192.168.1.2',net) == (0,'roku:ecp')
        assert ssdp_location(b'HTTP/1.1 200 OK\r\nLOCATION: http://8.8.8.8/x\r\n\r\n','192.168.1.2',net) is None
        token = b'SI08-test-token'
        reply = struct.pack('!BBHHH', 0, 0, 0, 99, 1) + token
        assert echo_matches(reply, token, 1)
        assert echo_matches(bytes([0x45]) + b'\0'*19 + reply, token, 1)
        assert not echo_matches(reply, b'wrong', 1)
        assert not echo_matches(reply, token, 2)
        assert icmp_checksum(bytes.fromhex('0800000012340001')) == 0xe5ca
        q = '11.1.168.192.in-addr.arpa'
        target_name = dns_name('aiwa-tv.local')
        answer = struct.pack('!6H', 42, 0x8400, 1, 1, 0, 0) + dns_name(q) + struct.pack('!HH', 12, 1) + b'\xc0\x0c' + struct.pack('!HHIH',12,1,10,len(target_name)) + target_name
        assert ptr_answers(answer,42,q) == ['aiwa-tv.local']
        assert not ptr_answers(answer,43,q)
        assert not ptr_answers(answer[:-1],42,q)
        assert hostname_hints(['aiwa-tv.local']) == ['AIWA']
        assert hostname_hints(['notaiwa.local']) == []
        assert 'não confirmado' in classify([],[],['aiwa-tv.local'])
        assert 'desconhecido' in classify([],['ICMP respondeu'],[])
        assert export_results([('192.168.1.11',[],['ICMP respondeu'],[])],{})['devices'][0]['ip']=='192.168.1.11'
        assert 'Roku detectado' in classify([('SSDP unicast','Roku','Não informado','Não informado','Roku OS (anunciado)')],[],[])
        assert 'Possível Roku' in classify([],['TCP 8060 aberto — possível Roku; não confirma identidade'],[])
        assert 'Roku provável' in classify([],['mDNS unicast _roku._tcp.local'],[])
        assert 'Android' in classify([],['mDNS unicast _androidtvremote2._tcp.local'],[])
        assert 'Receptor' in classify([],['mDNS unicast _googlecast._tcp.local'],[])
        assert 'desconhecido' in classify([],['ICMP respondeu'],['x01200example.local'])
        assert mac_prefix('00:11:22:33:44:55') == '001122334455'
        assert mac_prefix('02:11:22:33:44:55') is None
        assert oui_vendor('00:11:22:33:44:55',{'001122':'Example','0011223':'More specific'})=='More specific'
        assert 'Android' in classify([],[],['android.local'])
        assert 'LG webOS' in classify([],['TCP 3000 aberto — possível LG webOS; não confirma fabricante'],[])
        assert 'SMB' in classify([],['TCP 445 aberto — possível serviço SMB, não confirma Windows'],[])
        assert netbios_names(b'invalid',42)==[]
        assert netbios_names(struct.pack('!6H',43,0x8000,0,0,0,0),42)==[]
        assert 'Somente inventário DHCP' in classify([],['Somente inventário — não respondeu ao scanner'],['android.local'])
        assert 'Samsung' in classify([('Samsung API','Samsung','TV','Não informado','Tizen')],['TCP 8060 aberto'],[])
        print('34 verificações de lógica aprovadas (sem rede).')
        return
    print('SmartInstaller v0.14 LAB — descoberta e diagnóstico (somente leitura)')
    print('Conecte-se à rede privada autorizada. Sem VPN durante o teste.')
    detected = wifi()
    if detected:
        print('Wi-Fi detectado:', *detected)
    if args.shortcut_authorized:
        if not detected:
            print('Cancelado: Wi-Fi nao detectado automaticamente. Conecte-se a rede autorizada e tente novamente; nenhum scan iniciado.')
            return
        ip, mask = detected
    else:
        if not detected:
            print('Abra Ajustes > Wi-Fi > (i) para conferir IP e máscara do iPhone.')
        ip = input('IP do iPhone' + (' ['+detected[0]+']' if detected else '') + ': ').strip() or (detected[0] if detected else '')
        mask = input('Máscara' + (' ['+detected[1]+']' if detected else '') + ': ').strip() or (detected[1] if detected else '')
    try:
        net, own = scope(ip, mask)
        if detected and (str(own) != detected[0] or net != scope(*detected)[0]):
            raise ValueError('A faixa informada não corresponde ao Wi-Fi detectado.')
    except ValueError as e:
        print('Configuração inválida:', e)
        return
    target = None
    if args.target:
        try:
            target = I.IPv4Address(args.target)
            if target not in net or target == own or target in (net.network_address, net.broadcast_address):
                raise ValueError('Alvo fora dos hosts autorizados.')
        except ValueError as exc:
            print('Alvo inválido:', exc); return
    dns_server = None
    if args.dns_server:
        try:
            dns_server = I.IPv4Address(args.dns_server)
            if dns_server not in net or dns_server in (own, net.network_address, net.broadcast_address):
                raise ValueError('DNS fora dos hosts locais autorizados.')
        except ValueError as exc:
            print('DNS inválido:', exc); return
    print('Faixa consultada:', net, '| alvo:', target or 'todos os hosts')
    if dns_server:
        print('DNS local opcional:', dns_server, '— consultas PTR podem ser encaminhadas pelo servidor.')
    if not args.shortcut_authorized and input('Possui autorização para esta faixa? Digite SIM: ').strip().upper() != 'SIM':
        print('Cancelado.')
        return
    if args.shortcut_authorized:
        print('Modo Atalhos: autorizacao deve ter sido confirmada na interface antes da execucao.', flush=True)
    try:
        inventory = read_inventory(args.inventory,net,own,read_oui(args.oui))
    except (OSError,ValueError,csv.Error) as exc:
        print('Inventário inválido:',type(exc).__name__); return
    print('Descoberta SSDP e mDNS (experimental no iOS)...', flush=True)
    if target:
        ssdp, mdns, ss, ms = {}, {}, {'omitido':'alvo único'}, {'omitido':'alvo único'}
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(multicast, net, own, 'SSDP')
            b = pool.submit(multicast, net, own, 'mDNS')
            ssdp, ss = a.result()
            mdns, ms = b.result()
    print('SSDP:', dict(ss), '| mDNS:', dict(ms), flush=True)
    if not target:
        print('Sem resposta multicast pode indicar restrição do iOS ou da rede; prosseguindo por ICMP e TCP.')
    print('Descoberta ICMP experimental, um pedido por host autorizado.', flush=True)
    hosts = [target] if target else [h for h in net.hosts() if h != own]
    stats, results = Counter(), []
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = [pool.submit(probe, h, ssdp.get(str(h), ()), mdns.get(str(h), ()), own, bool(target)) for h in hosts]
        for i, job in enumerate(as_completed(jobs), 1):
            try:
                ip, identities, evidence, counts = job.result()
                stats.update(counts)
                if identities or evidence:
                    results.append((ip, identities, evidence))
                    print('\nResposta:', ip, flush=True)
                    for row in identities:
                        print(' | '.join(row), flush=True)
                        print('  ' + compatibility(*row[1:]), flush=True)
                    if not identities:
                        print('  Equipamento não identificado; não necessariamente uma TV.', flush=True)
                    print('  Evidências:', '; '.join(evidence), flush=True)
            except Exception as exc:
                stats['falha_' + type(exc).__name__] += 1
            if i % 20 == 0 or i == len(hosts):
                print('Consultados: %d/%d' % (i, len(hosts)), flush=True)
    print('\nRecuperação: ICMP espaçado e mDNS direto mesmo sem ping...', flush=True)
    known={ip for ip,ids,ev in results}
    missing=[h for h in hosts if str(h) not in known]
    with ThreadPoolExecutor(max_workers=6) as pool:
        retry={pool.submit(recover_host,h,own):str(h) for h in missing}
        for index,job in enumerate(as_completed(retry),1):
            try:
                ip,ids,ev,counts=job.result()
                stats.update(counts)
                if ev:
                    results.append((ip,ids,ev))
                    print('Recuperado:',ip,'|','; '.join(ev),flush=True)
            except Exception as exc:
                stats['recuperacao_falhou_'+type(exc).__name__]+=1
            if index%20==0 or index==len(missing):
                print('Recuperação: %d/%d'%(index,len(missing)),flush=True)
    print('Hosts recuperados:',stats.get('hosts_recuperados',0),flush=True)
    print('Identificando serviços dos hosts encontrados (SSDP e mDNS unicast)...', flush=True)
    refined = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        pending = {pool.submit(refine_identity, ip, own, net, ids, ev):(ip,ids,ev) for ip,ids,ev in results}
        for job in as_completed(pending):
            ip,ids,ev = pending[job]
            try:
                ids,ev,counts = job.result()
                stats.update(counts)
            except Exception as exc:
                stats['identificacao_unicast_falhou_'+type(exc).__name__] += 1
            refined.append((ip,ids,ev))
    results = refined
    print('\nConsultando nomes de rede dos endereços encontrados (UDP unicast)...', flush=True)
    enriched = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        pending = {pool.submit(enrich, ip, own, dns_server):(ip, ids, ev) for ip, ids, ev in results}
        for job in as_completed(pending):
            ip, ids, ev = pending[job]
            try:
                names, states = job.result()
                for method, status in states.items():
                    stats[method+'_'+status] += 1
            except Exception:
                names = []
                stats['enriquecimento_falhou'] += 1
            enriched.append((ip, ids, ev, names))
    # Inventory may add known leases without asserting that the devices are online.
    combined=[]
    for ip,ids,ev,names in enriched:
        inv_names,inv_ev=inventory.get(ip,([],[]))
        combined.append((ip,ids,sorted(set(ev+inv_ev)),sorted(set(names+inv_names))))
    present={x[0] for x in combined}
    for ip,(names,ev) in inventory.items():
        if ip not in present and (not target or ip==str(target)):
            combined.append((ip,[],ev+['Somente inventário — não respondeu ao scanner'],names))
    enriched=combined
    enriched.sort(key=lambda item: I.IPv4Address(item[0]))
    print('\n=== LISTA FINAL DE ENDEREÇOS COM RESPOSTA OU INVENTÁRIO ===')
    if not enriched:
        print('Nenhum endereço com resposta ou inventário reconhecido.')
    for ip, identities, evidence, names in enriched:
        print('IP:', ip)
        if identities:
            for row in identities:
                print('  ' + ' | '.join(row))
        else:
            print('  Identidade desconhecida (não necessariamente TV)')
        print('  Hostname:', ', '.join(names) or 'Não informado')
        print('  Classificação:', classify(identities, evidence, names))
        for row in identities:
            print('  Diagnóstico SKY+:', compatibility(*row[1:]))
        print('  Evidências:', '; '.join(evidence) or 'Identidade via protocolo')
    print('=== FIM DA LISTA ===')
    print('\nEndereços com identidade ou anúncio via API/UPnP/SSDP:', sum(bool(x[1]) for x in results))
    print('Endereços com respostas sem identidade:', sum(not x[1] for x in results))
    print('Hosts com resposta ICMP:', stats.get('icmp_respondeu', 0))
    print('Endereços somente no inventário (atividade não confirmada):', len(enriched)-len(results))
    print('Resumo de consultas:', dict(stats))
    print('Recusas TCP isoladas ficam no resumo. UPnP/mDNS e portas abertas não garantem que seja TV ou box.')
    print('Ausência de resposta não prova ausência da TV nem incompatibilidade. Nenhum dado foi enviado pelo scanner.')
    if args.report:
        output = Path(__file__).resolve().with_name('smartinstaller-results.json')
        payload = export_results(enriched, {'created_at':datetime.now().isoformat(timespec='seconds'), 'consulted':len(hosts), 'complete':True, 'responding_hosts':len(results), 'inventory_only':len(enriched)-len(results), 'icmp_hosts':stats.get('icmp_respondeu',0), 'ssdp':dict(ss), 'mdns':dict(ms), 'stats':dict(stats)})
        try:
            tmp = output.with_suffix('.json.tmp')
            tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
            tmp.replace(output)
            print('Resultados para interface: smartinstaller-results.json (local; não compartilhar dados brutos).')
        except OSError as exc:
            print('Falha ao salvar JSON:', error_kind(exc))
        print('Relatorio local: smartinstaller-report.txt (sobrescrito a cada execucao). Nao compartilhe IPs ou identificadores do cliente.')


if __name__ == '__main__':
    main()
