"""Execute consecutive 128K Gigascreen frames, startup variations and player stop."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import zipfile
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from gigascreen.conversion import decode_screen
from gigascreen import viewer_assets


def capture(harness,snapshot,frames,extra=()):
    prefix = ['dotnet',str(harness)] if harness.suffix.lower()=='.dll' else [str(harness)]
    run = subprocess.run(prefix+[str(snapshot),'model=128k',f'frames={frames}','quiet=1',*extra],
                         capture_output=True,text=True,check=True)
    match = re.search(r'^Harness frame image: (.+)$',run.stdout,re.M)
    if match is None:
        raise RuntimeError('No captured ULA frame: '+run.stdout)
    path = Path(match[1].strip())
    with Image.open(path) as image:
        pixels = list(image.convert('RGB').crop((32,24,288,216)).get_flattened_data())
    state = path.with_suffix('.txt').read_text()
    bank = int(re.search(r'ScreenBank=(\d)',state)[1])
    path.unlink()
    path.with_suffix('.txt').unlink()
    return [tuple(205 if v==215 else v for v in rgb) for rgb in pixels],bank,state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--harness',type=Path,required=True)
    parser.add_argument('--snapshot',type=Path,default=ROOT/'samples/gigascreen/colour_card_color_gigascreen_128k.sna')
    parser.add_argument('--pasmo',type=Path,help='Also rebuild the developer pack and execute its loader example')
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    source,harness = args.snapshot.resolve(),args.harness.resolve()
    expected = [list(decode_screen(source.with_name(source.stem+suffix).read_bytes()).get_flattened_data())
                for suffix in ('_frame_a.scr','_frame_b.scr')]
    records = []

    def check(path,frames,kind,extra=()):
        pixels,bank,state = capture(harness,path,frames,extra)
        errors = [sum(a!=b for a,b in zip(pixels,frame)) for frame in expected]
        if min(errors):
            raise AssertionError(f'{kind}: captured frame is neither exported screen: {errors}')
        phase = ('Identical' if errors==[0,0] else 'A' if errors[0]==0 else 'B')
        record = {'case':kind,'frames':frames,'screen_bank':bank,'captured_frame':phase,
                  'pixel_mismatches':min(errors),'pixels_compared':49152}
        records.append(record)
        print(json.dumps(record),flush=True)
        return phase,bank,state

    with tempfile.TemporaryDirectory(prefix='gigascreen-validation-') as directory:
        folder = Path(directory)
        for delay in (0,477,2700):
            snapshot = source
            if delay:
                data = bytearray(source.read_bytes())
                stub = b'\xf3\x01'+struct.pack('<H',delay)+b'\x0b\x78\xb1\x20\xfb\xc3\x00\x80'
                data[27+0x5000:27+0x5000+len(stub)] = stub
                data[49179:49181] = struct.pack('<H',0x9000)
                snapshot = folder/'delayed.sna'
                snapshot.write_bytes(data)
            phases = {}
            for frames in (4,5,6,7,60,61):
                phase,bank,_ = check(snapshot,frames,'startup_delay_'+str(delay))
                phases[frames] = phase,bank
            for a,b in ((4,5),(5,6),(6,7),(60,61)):
                if phases[a][1] == phases[b][1]:
                    raise AssertionError('Physical display bank did not alternate')
                if expected[0]!=expected[1] and phases[a][0] == phases[b][0]:
                    raise AssertionError('Captured ULA frames did not alternate')
            # A completed ULA capture is the phase oracle. At the harness's
            # instruction boundary the next IRQ may already have switched banks.
            if phases[4][0] != phases[60][0] or phases[5][0] != phases[61][0]:
                raise AssertionError('Long-run phase drift')
        # Execute the actual public stop routine through a safe CALL/DI-HALT stub.
        data = bytearray(source.read_bytes())
        stop = viewer_assets()[1]['viewer_stop']
        stub = b'\xcd'+struct.pack('<H',stop)+b'\x76\xc3\x03\x90'
        data[27+0x5000:27+0x5000+len(stub)] = stub
        stopped = folder/'stopped.sna'
        stopped.write_bytes(data)
        for frames in (8,9):
            phase,bank,state = check(stopped,frames,'viewer_stop',('pc=5:0x9000',))
            if bank != 5 or (expected[0]!=expected[1] and phase!='A'):
                raise AssertionError('Stop did not restore frame A')
        if args.pasmo:
            pack = source.with_name(source.stem+'_developer.zip')
            build = folder/'pack'
            with zipfile.ZipFile(pack) as archive:
                archive.extractall(build)
            subprocess.run([sys.executable,str(build/'build.py'),'--pasmo',str(args.pasmo.resolve()),
                            '--output',str(build/'rebuilt')],check=True)
            if (build/'rebuilt/picture.sna').read_bytes() != source.read_bytes():
                raise AssertionError('Developer pack rebuild is not byte-identical')
            for frames in (8,9,10,11):
                check(build/'rebuilt/loader_example.sna',frames,'assembled_loader')
    report = {'snapshot_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
              'checks':records,'physical_hardware_tested':False}
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('Passed consecutive-frame, startup, long-run and stop checks; optional pack/loader verified.')


if __name__=='__main__':main()
