import urllib.request

html = urllib.request.urlopen('http://127.0.0.1:8000/').read().decode('utf-8')

assert 'id="btn-toggle-direction"' not in html, 'Duplicate direction button still present!'
assert 'id="btn-toggle-bgm"' not in html, 'Duplicate BGM button still present!'
assert 'id="btn-toggle-sfx"' not in html, 'Duplicate SFX button still present!'

assert 'id="btn-open-mixer"' in html, 'Mixer button must be present in settings popover'
assert 'id="btn-open-crawler"' in html, 'Crawler button must be present in settings popover'
assert 'id="select-popover-direction"' in html, 'Reading flow select must be present in settings'
assert 'id="checkbox-popover-sfx"' in html, 'SFX checkbox must be present in settings'
assert 'id="checkbox-popover-bgm"' in html, 'BGM checkbox must be present in settings'

print("HTML STRUCTURE VALIDATION PASSED: Top bar is streamlined and no duplicate options exist!")
