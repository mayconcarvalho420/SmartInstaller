#!/usr/bin/env python3
"""SmartInstaller Android LAB: desktop with official Android SDK tools.
Only explicitly selected, previously authorized ADB targets. No auto-connect,
root, DRM bypass, security changes, account access or credential collection.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PACKAGE = "br.com.skymais"
STORE = "https://play.google.com/store/apps/details?id=" + PACKAGE
ACTIVATION = "https://www.skymais.com.br/ativar"
API_RELEASE = {23:"6",24:"7.0",25:"7.1",26:"8.0",27:"8.1",28:"9",29:"10",30:"11",31:"12",32:"12",33:"13",34:"14",35:"15",36:"16",37:"17"}
PROPS = {
    "manufacturer":"ro.product.manufacturer", "model":"ro.product.model",
    "release":"ro.build.version.release", "sdk":"ro.build.version.sdk",
    "build":"ro.build.id", "description":"ro.build.description",
    "tags":"ro.build.tags", "type":"ro.build.type",
    "patch":"ro.build.version.security_patch", "abi":"ro.product.cpu.abilist",
    "primary_abi":"ro.product.cpu.abi", "boot_state":"ro.boot.verifiedbootstate",
    "device_locked":"ro.boot.flash.locked"
}


def run(tool, *args, timeout=25):
    path = shutil.which(tool)
    if not path:
        raise RuntimeError("Ferramenta não encontrada: " + tool + ". Instale Android SDK Platform/Build Tools no computador.")
    p = subprocess.run([path, *args], text=True, capture_output=True, timeout=timeout, check=False)
    if p.returncode:
        raise RuntimeError(tool + " falhou: " + (p.stderr or p.stdout).strip()[:400])
    return p.stdout.strip()


def adb(serial, *args, timeout=25):
    return run("adb", "-s", serial, *args, timeout=timeout)


def flags(info):
    out = []
    try:
        sdk = int(info.get("sdk", ""))
    except (ValueError, TypeError):
        sdk = None
    expected = API_RELEASE.get(sdk)
    release = str(info.get("release",""))
    if expected and release and not (release == expected or release.startswith(expected+".") or (sdk == 32 and release == "12L")):
        out.append("Versão Android diverge do SDK informado.")
    if sdk is None:
        out.append("SDK não confirmado.")
    build = " ".join(str(info.get(k,"")) for k in ("build","description"))
    if re.search(r"\bNRD91N\b",build,re.I) and not release.startswith("7.0"):
        out.append("NRD91N corresponde ao Android 7.0 no AOSP; versão exibida é inconsistente.")
    if "test-keys" in str(info.get("tags","")) + " " + build:
        out.append("Firmware com test-keys; procedência/segurança não confirmadas.")
    if info.get("type") in ("eng","userdebug") or re.search(r"(?:-eng\b|-userdebug\b)",build):
        out.append("Compilação de engenharia/depuração; não validar como aparelho de produção.")
    if info.get("boot_state") in ("orange","yellow","red") or info.get("device_locked") == "0":
        out.append("Boot verificado ou bloqueio do bootloader requer avaliação.")
    return out


def authorized_devices(raw):
    """Only explicitly ADB-authorized devices; no automatic network connection."""
    return [fields[0] for row in raw.splitlines()
            if len(fields := row.split()) >= 2 and fields[1] == "device"]


def choose_authorized():
    devices = authorized_devices(run("adb","devices","-l"))
    if not devices:
        raise RuntimeError("Nenhum dispositivo autorizado. Conecte e autorize a TV pelo procedimento oficial do fabricante.")
    for i, serial in enumerate(devices,1):
        print("%d. %s"%(i,serial))
    try:
        chosen=int(input("Número da TV conferida presencialmente (0 cancela): "))
    except ValueError:
        raise RuntimeError("Seleção inválida.")
    if not 1 <= chosen <= len(devices):
        raise RuntimeError("Cancelado ou seleção inválida.")
    confirmation("Confirmar autorização do cliente e a TV selecionada.")
    return devices[chosen-1]


def check_device(serial):
    rows = run("adb","devices").splitlines()
    if not any(len(r.split()) >= 2 and r.split()[0] == serial and r.split()[1] == "device" for r in rows):
        raise RuntimeError("Selecione um aparelho em estado device, previamente pareado e autorizado. Não tentaremos conectar automaticamente.")


def installed(serial, package):
    raw = adb(serial,"shell","pm","list","packages",package)
    return "package:"+package in raw.splitlines()


def diagnose(serial):
    check_device(serial)
    info = {k:adb(serial,"shell","getprop",prop)[:250] for k,prop in PROPS.items()}
    features = adb(serial,"shell","pm","list","features")
    info["tv_features"] = [x for x in ("android.software.leanback","android.hardware.type.television") if "feature:"+x in features.splitlines()]
    info["play_store_present"] = installed(serial,"com.android.vending")
    info["sky_package_present"] = installed(serial,PACKAGE)
    info["warnings"] = flags(info)
    info["play_protect_certification"] = "Verificar manualmente na Play Store; presença da loja não prova certificação."
    info["widevine"] = "Não verificado; consultar diagnóstico DRM local e reprodução oficial."
    info["playback"] = "Não validada."
    return info


def approve(info, certified):
    if info["warnings"]:
        raise RuntimeError("Instalação bloqueada: inconsistências de segurança/firmware. Consulte o fabricante.")
    if not certified:
        raise RuntimeError("Confirme presencialmente a certificação Play Protect antes da instalação.")
    if not info["tv_features"]:
        raise RuntimeError("Recursos Android TV não identificados. Não forçar instalação de APK.")


def sha256(path):
    with path.open("rb") as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()


def pin(value):
    value = value.lower().replace(":","")
    if not re.fullmatch(r"[0-9a-f]{64}",value):
        raise RuntimeError("Pin SHA-256 inválido.")
    return value


def apk_check(path, expected_hash, expected_cert, info):
    if not path.is_file() or path.suffix.lower() != ".apk":
        raise RuntimeError("Forneça um APK único autorizado; splits/APKS não são suportados.")
    if sha256(path) != pin(expected_hash):
        raise RuntimeError("SHA-256 do APK não corresponde ao valor oficial autorizado.")
    cert = run("apksigner","verify","--print-certs",str(path))
    found = re.findall(r"Signer #\d+ certificate SHA-256 digest:\s*([a-fA-F0-9:]+)",cert)
    if len(found) != 1 or pin(found[0]) != pin(expected_cert):
        raise RuntimeError("Certificado não corresponde ao pin oficial autorizado.")
    badging = run("aapt2","dump","badging",str(path))
    pkg = re.search(r"^package:\s+name='([^']+)'",badging,re.M)
    min_sdk = re.search(r"^sdkVersion:'(\d+)'",badging,re.M)
    max_sdk = re.search(r"^maxSdkVersion:'(\d+)'",badging,re.M)
    if not pkg or pkg.group(1) != PACKAGE:
        raise RuntimeError("Pacote diferente do identificador oficial conhecido.")
    if not min_sdk or int(info["sdk"]) < int(min_sdk.group(1)):
        raise RuntimeError("SDK insuficiente ou requisito não identificado.")
    if max_sdk and int(info["sdk"]) > int(max_sdk.group(1)):
        raise RuntimeError("SDK superior ao máximo declarado.")
    native = re.search(r"^native-code:(.*)$",badging,re.M)
    if native:
        abis = set(re.findall(r"'([^']+)'",native.group(1)))
        if not abis.intersection((info["abi"] or info["primary_abi"]).split(",")):
            raise RuntimeError("ABI incompatível.")
    if not re.search(r"^leanback-launchable-activity:",badging,re.M):
        raise RuntimeError("APK não declara atividade Leanback para TV.")
    return True


def confirmation(message):
    print(message)
    if input("Digite SIM para confirmar a operação neste aparelho autorizado: ").strip().upper() != "SIM":
        raise RuntimeError("Cancelado.")


def launch_sky(serial):
    check_device(serial)
    if not installed(serial, PACKAGE):
        raise RuntimeError("SKY+ não localizado no aparelho.")
    raw = adb(serial,"shell","cmd","package","resolve-activity","--brief","-a",
              "android.intent.action.MAIN","-c","android.intent.category.LEANBACK_LAUNCHER","-p",PACKAGE)
    components = [line.strip() for line in raw.splitlines()
                  if re.fullmatch(re.escape(PACKAGE)+r"/[A-Za-z0-9_.$]+",line.strip())]
    if len(components) != 1:
        raise RuntimeError("Atividade de TV não identificada. Abra o app manualmente.")
    result = adb(serial,"shell","am","start","-W","-n",components[0])
    if not re.search(r"^Status:\s*ok\s*$",result,re.M|re.I):
        raise RuntimeError("Abertura não confirmada. Abra manualmente e confira a tela.")
    print("Aplicativo aberto. Instalação verificada; login e liberação ficam fora do escopo.")


def verified_install(serial, args, info):
    if not (args.apk and args.sha256 and args.cert_sha256):
        raise RuntimeError("APK oficial + hash + pin de certificado fornecidos por canal autorizado são obrigatórios.")
    # Copy into a private temporary directory; validate the actual file being installed.
    if not args.apk.is_file() or args.apk.suffix.lower() != ".apk":
        raise RuntimeError("Forneça um APK único autorizado.")
    with tempfile.TemporaryDirectory(prefix="smartinstaller-") as directory:
        path = Path(directory)/"sky.apk"
        shutil.copyfile(args.apk,path)
        apk_check(path,args.sha256,args.cert_sha256,info)
        confirmation("Instalar APK oficial validado neste aparelho. Nenhum login ou alteração de proteção.")
        check_device(serial)
        if installed(serial,PACKAGE):
            raise RuntimeError("Pacote já instalado; nenhuma sobrescrita realizada.")
        result = adb(serial,"install",str(path),timeout=180)
        if not re.search(r"^Success\s*$",result,re.M) or not installed(serial,PACKAGE):
            raise RuntimeError("Instalação não confirmada; consulte o aparelho e a loja oficial.")
        print("Pacote instalado e presença verificada. Abra o aplicativo para aceite técnico.")


def open_store(serial, info):
    if not info["play_store_present"]:
        raise RuntimeError("Google Play não encontrada; use canal oficial do fabricante.")
    confirmation("Abrir ficha SKY+ na Play Store da TV. Cliente confirma instalação na loja.")
    check_device(serial)
    result=adb(serial,"shell","am","start","-W","-a","android.intent.action.VIEW",
               "-d","market://details?id="+PACKAGE,"-p","com.android.vending")
    if not re.search(r"^Status:\s*ok\s*$",result,re.M|re.I):
        raise RuntimeError("Abertura da loja não confirmada. Pesquise SKY+ manualmente.")
    print("Loja aberta; disponibilidade e instalação não confirmadas.")


def self_test():
    assert flags({"sdk":"31","release":"12","tags":"release-keys","type":"user"}) == []
    assert flags({"sdk":"24","release":"12","description":"dolphin_fvd_p1-eng 7.0 NRD91N test-keys"})
    assert flags({"sdk":"31","release":"12","build":"NRD91N"})
    assert pin("a"*64) == "a"*64
    try:
        pin("invalid")
    except RuntimeError:
        pass
    else:
        raise AssertionError("pin")
    try:
        approve({"warnings":["risco"],"tv_features":["android.software.leanback"]},True)
    except RuntimeError:
        pass
    else:
        raise AssertionError("security gate")
    assert authorized_devices("List of devices attached\nabc device product:tv\ndef unauthorized\nghi offline") == ["abc"]
    print("7 verificações de lógica aprovadas (sem equipamento físico).")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("devices","diagnose","store","install","launch","workflow","wizard","self-test"))
    p.add_argument("--serial")
    p.add_argument("--certified",action="store_true",help="Certificação Play Protect conferida presencialmente")
    p.add_argument("--apk",type=Path)
    p.add_argument("--sha256",help="SHA-256 fornecido pela distribuidora autorizada")
    p.add_argument("--cert-sha256",help="Pin do certificado fornecido pela distribuidora autorizada")
    args=p.parse_args()
    try:
        if args.action=="self-test":
            self_test();return 0
        if args.action=="devices":
            print(run("adb","devices","-l"));return 0
        wizard = args.action=="wizard"
        if wizard:
            if args.serial or args.certified:
                raise RuntimeError("No assistente, selecione o aparelho e confirme certificação presencialmente.")
            args.serial=choose_authorized()
            args.action="workflow"
        if not args.serial:
            raise RuntimeError("Informe --serial do dispositivo já autorizado.")
        info=diagnose(args.serial)
        print(json.dumps(info,ensure_ascii=False,indent=2))
        if args.action=="diagnose":return 0
        if wizard:
            if info["warnings"]:
                raise RuntimeError("Firmware inconsistente: instalação automática bloqueada. Consulte o fabricante.")
            confirmation("Na TV, confirme Play Protect certificado em Play Store > Configurações > Sobre. Se não puder confirmar, cancele.")
            args.certified=True
        approve(info,args.certified)
        print("Alvo selecionado:",info["manufacturer"],info["model"],"| Android",info["release"])
        if args.action=="store":
            open_store(args.serial,info)
        elif args.action=="install":
            if info["sky_package_present"]:
                raise RuntimeError("Pacote já instalado; atualize pela loja oficial. Não sobrescrever.")
            verified_install(args.serial,args,info)
        elif args.action=="launch":
            confirmation("Abrir SKY+ já instalado no aparelho selecionado.")
            launch_sky(args.serial)
        elif args.action=="workflow":
            if info["sky_package_present"]:
                confirmation("SKY+ já instalado. Abrir para conferir a instalação.")
                launch_sky(args.serial)
            elif args.apk or args.sha256 or args.cert_sha256:
                verified_install(args.serial,args,info)
                confirmation("Abrir aplicativo recém-instalado para teste presencial.")
                launch_sky(args.serial)
            else:
                open_store(args.serial,info)
                confirmation("Após instalar pela loja oficial, confirme para verificar o pacote e abrir.")
                launch_sky(args.serial)
        print("Aceite: confirmar aplicativo instalado e abertura na TV selecionada. Login e liberação do produto são manuais e não fazem parte deste fluxo.")
        return 0
    except (RuntimeError, OSError, subprocess.SubprocessError, ValueError) as exc:
        print("Operação interrompida:",str(exc),file=sys.stderr);return 1


if __name__=="__main__":
    sys.exit(main())
