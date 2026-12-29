import os, socket, subprocess, sys, time, shutil, urllib.request
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright, expect

@pytest.fixture(scope='module')
def live_server(tmp_path_factory):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env=os.environ|{'UNORDINARY_DB':str(tmp_path_factory.mktemp('browser')/'browser.sqlite')}
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],env=env,cwd=Path(__file__).parents[1],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    url=f'http://127.0.0.1:{port}'
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(url+'/api/health',timeout=.2) as r:
                    if r.status==200:break
            except OSError: time.sleep(.1)
        else: pytest.fail('Server did not start')
        yield url
    finally:
        proc.terminate();proc.wait(timeout=10)

@pytest.fixture
def browser_page(live_server):
    with sync_playwright() as p:
        exe=os.getenv('CHROMIUM_PATH')
        if not exe and not Path(p.chromium.executable_path).is_file(): exe=shutil.which('chromium')
        browser=p.chromium.launch(headless=True,**({'executable_path':exe} if exe else {}))
        page=browser.new_page(viewport={'width':390,'height':844});page.goto(live_server)
        try: yield page
        finally:browser.close()

def test_discover_try_save_and_collection(browser_page):
    p=browser_page
    expect(p.get_by_role('heading',name='Cup Kingdom',exact=True)).to_be_visible()
    p.get_by_label('Time',exact=True).select_option('10');p.get_by_role('button',name='Find my experience').click()
    expect(p.get_by_role('heading',name='The Story Circle')).to_be_visible();expect(p.get_by_role('heading',name='Cup Kingdom',exact=True)).to_have_count(0)
    p.locator('article').filter(has=p.get_by_role('heading',name='The Story Circle')).get_by_role('button').click()
    expect(p.get_by_role('heading',name='The Story Circle')).to_be_visible()
    p.get_by_role('button',name='We tried it!').click();expect(p.get_by_role('button',name='Tried ✓')).to_be_visible()
    p.get_by_role('button',name='Save for later').click();expect(p.get_by_role('button',name='Remove from saved')).to_be_visible()
    p.get_by_role('button',name='My collection').click();expect(p.get_by_role('heading',name='The Story Circle')).to_have_count(2)
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')

def test_remix_pending_and_not_published(browser_page):
    p=browser_page
    p.locator('article').filter(has=p.get_by_role('heading',name='Cup Kingdom',exact=True)).get_by_role('button').click()
    p.get_by_role('button',name='Reinvent this').click();p.get_by_label('Experience name').fill('Paper Kingdom');p.get_by_label('What did you change?').fill('We added a paper map to the kingdom.')
    p.get_by_role('button',name='Submit for review').click();expect(p.get_by_role('status').filter(has_text='Saved for review')).to_be_visible()
    p.get_by_role('button',name='My collection').click();expect(p.get_by_role('heading',name='Paper Kingdom')).to_be_visible()
    p.get_by_role('button',name='Discover',exact=True).click();expect(p.get_by_role('heading',name='Cup Kingdom',exact=True)).to_be_visible();expect(p.get_by_role('heading',name='Paper Kingdom')).to_have_count(0)

def test_desktop_layout_keyboard(browser_page):
    p=browser_page;p.set_viewport_size({'width':1280,'height':900});p.keyboard.press('Tab');expect(p.get_by_role('link',name='Skip to content')).to_be_focused();p.keyboard.press('Enter');assert p.evaluate('document.activeElement.id')=='main';assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')

def test_share_link_and_deep_link(browser_page):
    p=browser_page
    p.locator('article').filter(has=p.get_by_role('heading',name='Cup Kingdom',exact=True)).get_by_role('button').click()
    p.get_by_role('button',name='Share link').click()
    expect(p.get_by_label('Shareable experience link')).to_have_value(p.url)
    assert '?experience=cup-kingdom' in p.url
    p.reload()
    expect(p.get_by_role('heading',name='Cup Kingdom',exact=True)).to_be_visible()
