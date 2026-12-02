import os, sys, pathlib, tempfile, subprocess
os.environ['QT_QPA_PLATFORM']='offscreen'
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fpm_gui import *
help_text=(ROOT/'tests/fpm-1.18.0-help.txt').read_text()
options,types=parse_help(help_text)
assert len(options)==sum(1 for line in help_text.splitlines() if re.match(r'^    --|^    -\w, --',line)), len(options)
assert 'pacman' in types and 'empty' in types
args=build_argv('fpm','dir','tar',[('--name','a b')],'lib >= 1\nother',[('--force','',False)],'--prefix "/space here"',['a;$(touch nope)'])
assert args[-1]=='a;$(touch nope)' and args[-2]=='--'
assert 'lib >= 1' in args and '/space here' in args
app=W.QApplication([]); w=Window()
w.exe.setText(os.environ.get('FPM_TEST_EXECUTABLE','fpm'))
w.load_help()
def wait_until(test):
    timer=QtCore.QElapsedTimer(); timer.start()
    while not test() and timer.elapsed()<20000:
        app.processEvents(); QtCore.QThread.msleep(10)
    assert test(), 'timeout'
wait_until(lambda:w.help_proc is None)
assert w.options.count()==len(options)+sum('[no-]' in s for s,d in options)
with tempfile.TemporaryDirectory() as tmp:
    pathlib.Path(tmp,'hello.txt').write_text('hello')
    w.source.setCurrentText('dir'); w.target.setCurrentText('tar')
    w.fields['--name'].setText('hello'); w.fields['--chdir'].setText(tmp)
    w.fields['--package'].setText(tmp+'/result.tar'); w.inputs.addItem('hello.txt')
    w.start(); wait_until(lambda:w.proc is None)
    assert pathlib.Path(tmp,'result.tar').exists(), w.output.toPlainText()
    import tarfile
    with tarfile.open(tmp+'/result.tar') as tar: assert tar.extractfile(next(n for n in tar.getnames() if n.lstrip('./' )=='hello.txt')).read()==b'hello'
with tempfile.TemporaryDirectory() as tmp:
    fake=pathlib.Path(tmp,'slow-fpm')
    fake.write_text('#!/usr/bin/env python3\nimport time\nprint("live-output",flush=True)\ntime.sleep(60)\n')
    fake.chmod(0o755); w.exe.setText(str(fake)); w.start()
    wait_until(lambda:'live-output' in w.output.toPlainText())
    w.stop(); wait_until(lambda:w.proc is None)
    assert w.run.isEnabled()
w.exe.setText('/does/not/exist'); w.start(); wait_until(lambda:w.proc is None)
assert w.run.isEnabled()
print(f'PASS: {len(options)} option signatures, {len(types)} types; Qt discovery; real dir-to-tar; literal argv; missing executable')
w.close()
