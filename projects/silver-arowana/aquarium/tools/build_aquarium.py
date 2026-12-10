"""Assemble the 3D aquarium (step 5) from layout v1 (approved 2026-12-10 'ok'), the user's fish model and textures.

Outputs in aquarium/:
  index.html             page for the Artifact viewer / a web server (three.js r170 from jsDelivr, files next to it)
  aquarium-offline.html  one self-contained file (three.js, scripts, model, textures inlined)
  app.js, lib.js, models/arowana.json + -2048/-1024.jpg, textures/*.jpg
usage: python aquarium/tools/build_aquarium.py   (run tools/make_fish.py first when the model changes)
"""
import json, re, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
AQ = ROOT / 'aquarium'
SK = ROOT.parents[1] / '.agents/skills'
sys.path.insert(0, str(SK / 'publish-aquarium-web/scripts'))
from web_bundle import online_three_loader, offline_document, data_uri

INFO = {
    'arowana-1': ['シルバーアロワナ', 'Osteoglossum bicirrhosum',
                  '南米アマゾン川水系の浸水林や岸辺に暮らすアロワナの仲間。上向きの大きな口と下あごの1対のヒゲをもち、水面近くを泳いで、跳び上がって昆虫などを捕らえる。雄が口の中で卵と仔魚を守る。'],
}


def lib_js():
    parts = []
    for f in ['aquarium-state.mjs', 'mobile-quality.mjs', 'fish-watch.mjs']:
        parts.append(re.sub(r'^export ', '', (SK / 'build-aquarium-from-fish-model/assets' / f).read_text(encoding='utf8'), flags=re.M))
    return ('/* From .agents/skills/build-aquarium-from-fish-model/assets (aquarium-state.mjs, mobile-quality.mjs, fish-watch.mjs). */\n'
            '(() => {\n' + '\n'.join(parts) +
            '\nwindow.AquariumLib = { createAquariumState, chooseAquariumQuality, aquariumDrawingSize,'
            ' isTap, watchStart, followDelta, clampWatchCamera, nextWatchId, backScreenVisible };\n})();\n')


def main():
    proj = json.load(open(ROOT / 'project.json', encoding='utf8'))
    v = proj['layout']['version']
    L = json.load(open(ROOT / 'layout' / f'v{v}' / 'layout.json', encoding='utf8'))
    for f in L['fish']:
        f['model'] = 'arowana'
    L['info'] = INFO
    models = {'arowana': {'geometry': 'models/arowana.json', 'standard': 'models/arowana-2048.jpg', 'light': 'models/arowana-1024.jpg'}}
    woods = {o['id']: {'geometry': f"models/{Path(o['model']).stem}.json"} for o in L['objects'] if o.get('model')}
    woods['microsorum'] = {'geometry': 'models/microsorum.json', 'texture': 'models/microsorum-1024.jpg'}
    textures = {'sand': 'textures/garnet-sand.jpg', 'wood': 'textures/driftwood-bark.jpg', 'woodWeathered': 'textures/driftwood-bark-weathered.jpg'}
    (AQ / 'lib.js').write_text(lib_js(), encoding='utf8')
    shutil.copy(AQ / 'src' / 'app.js', AQ / 'app.js')
    page = (AQ / 'src' / 'page.html').read_text(encoding='utf8')
    assets = {'layout': L, 'models': {**models, **woods}, 'textures': textures}
    online = page.replace('__SCRIPTS__', '<script>window.AQUARIUM_ASSETS=' + json.dumps(assets, ensure_ascii=False) + ';</script>\n'
                          + online_three_loader(['lib.js', 'app.js']))
    head, sep, body = online.partition('<div')                     # full document (the Artifact host needs <!DOCTYPE html>)
    online = ('<!DOCTYPE html>\n<html lang="ja"><head>\n<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
              + head + '</head><body>\n' + sep + body + '\n</body></html>\n')
    (AQ / 'index.html').write_text(online, encoding='utf8')
    off = {'layout': L, 'textures': {k: data_uri(AQ / p) for k, p in textures.items()},
           'models': {k: {'geometry': data_uri(AQ / m['geometry'], 'application/json'), 'standard': data_uri(AQ / m['standard'])} for k, m in models.items()}}
    for m in off['models'].values():
        m['light'] = m['standard']
    off['models'].update({k: {kk: data_uri(AQ / vv, 'application/json' if vv.endswith('.json') else None) for kk, vv in m.items()} for k, m in woods.items()})
    (AQ / 'aquarium-offline.html').write_text(offline_document(page, 'AQUARIUM_ASSETS', off, [AQ / 'lib.js', AQ / 'app.js']), encoding='utf8')
    for p in ['index.html', 'aquarium-offline.html']:
        print(p, f'{(AQ / p).stat().st_size / 1e6:.2f} MB')


if __name__ == '__main__':
    main()
