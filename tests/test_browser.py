import os, socket, subprocess, sys, time, shutil, urllib.request, re
from pathlib import Path
import secrets

ADMIN_TEST_PASSWORD=secrets.token_urlsafe(24)
import pytest
from playwright.sync_api import sync_playwright, expect

@pytest.fixture(scope='module')
def live_server(tmp_path_factory):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env=os.environ|{'UNORDINARY_DB':str(tmp_path_factory.mktemp('browser')/'browser.sqlite'),'UNORDINARY_ADMIN_PASSWORD':ADMIN_TEST_PASSWORD}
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
    p.locator('#adjust').click()
    p.get_by_role('combobox',name='Time',exact=True).select_option('10');p.get_by_role('button',name='Find my experience').click()
    expect(p.get_by_role('heading',name='The Story Circle')).to_be_visible();expect(p.get_by_role('heading',name='Cup Kingdom',exact=True)).to_have_count(0)
    p.locator('article').filter(has=p.get_by_role('heading',name='The Story Circle')).get_by_role('button',name=re.compile('^View experience ')).click()
    expect(p.get_by_role('heading',name='The Story Circle')).to_be_visible()
    p.get_by_role('button',name='We tried it!').click();expect(p.get_by_role('button',name='Tried ✓')).to_be_visible()
    p.get_by_role('button',name='Save for later').click();expect(p.get_by_role('button',name='Remove from saved')).to_be_visible()
    p.get_by_role('button',name='My collection').click();expect(p.get_by_role('heading',name='The Story Circle')).to_have_count(2)
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')

def test_remix_pending_and_not_published(browser_page):
    p=browser_page
    p.locator('article').filter(has=p.get_by_role('heading',name='Cup Kingdom',exact=True)).get_by_role('button',name=re.compile('^View experience ')).click()
    p.get_by_role('button',name='Reinvent this').click();p.get_by_label('Experience name').fill('Paper Kingdom');p.get_by_label('What did you change?').fill('We added a paper map to the kingdom.')
    p.get_by_role('button',name='Submit for review').click();expect(p.get_by_role('status').filter(has_text='Saved for review')).to_be_visible()
    p.get_by_role('button',name='My collection').click();expect(p.get_by_role('heading',name='Paper Kingdom')).to_be_visible()
    p.get_by_role('button',name='Discover',exact=True).click();expect(p.get_by_role('heading',name='Cup Kingdom',exact=True)).to_be_visible();expect(p.get_by_role('heading',name='Paper Kingdom')).to_have_count(0)

def test_desktop_layout_keyboard(browser_page):
    p=browser_page;p.set_viewport_size({'width':1280,'height':900});p.keyboard.press('Tab');expect(p.get_by_role('link',name='Skip to content')).to_be_focused();p.keyboard.press('Enter');assert p.evaluate('document.activeElement.id')=='main';assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')

def test_share_link_and_deep_link(browser_page):
    p=browser_page
    p.locator('article').filter(has=p.get_by_role('heading',name='Cup Kingdom',exact=True)).get_by_role('button',name=re.compile('^View experience ')).click()
    p.get_by_role('button',name='Share link').click()
    expect(p.get_by_label('Shareable experience link')).to_have_value(p.url)
    assert '?experience=cup-kingdom' in p.url
    p.reload()
    expect(p.get_by_role('heading',name='Cup Kingdom',exact=True)).to_be_visible()


def test_missing_link_recovers(browser_page, live_server):
    page = browser_page
    page.goto(live_server + '?experience=missing')
    expect(page.get_by_role('alert')).to_contain_text('Experience not found')
    expect(page.get_by_role('heading', name='Cup Kingdom', exact=True)).to_be_visible()
    expect(page.locator('#detail')).to_be_hidden()
    expect(page).to_have_url(live_server + '/')


def test_activity_instructions(browser_page):
    page = browser_page
    page.set_viewport_size({'width': 1280, 'height': 900})
    page.locator('article').filter(has=page.get_by_role('heading', name='Cup Kingdom', exact=True)).get_by_role('button',name=re.compile('^View experience ')).click()
    detail = page.locator('#detail')
    expect(detail.get_by_role('heading', name='Cup Kingdom', exact=True)).to_be_visible()
    expect(detail.locator('ol li').first).to_be_visible()
    expect(detail.locator('.notice')).to_be_visible()
    expect(detail.get_by_role('button', name='Back to discovery')).to_be_visible()
    detail.get_by_role('button', name='Back to discovery').click()
    expect(page).to_have_url(page.url.split('?')[0])
    expect(detail).to_be_hidden()


def test_late_missing_link_does_not_interrupt_creation(browser_page, live_server):
    page = browser_page
    delayed = []
    page.route('**/api/experiences/missing', lambda route: delayed.append(route))
    page.route('**/api/experiences/missing/lineage', lambda route: route.fulfill(json=[]))
    page.goto(live_server + '?experience=missing')
    expect(page.locator('#detail')).to_be_visible()
    page.locator('nav [data-page=create]').click()
    with page.expect_response('**/api/experiences/missing') as missing:
        delayed[0].fulfill(status=404, json={'detail': 'Experience not found'})
    missing.value.finished()
    # Allow the rejected detail fetch and its UI handler to settle after navigation.
    page.evaluate('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
    expect(page.locator('#create')).to_be_visible()
    expect(page.get_by_role('alert')).to_be_hidden()


def test_category_and_surprise(browser_page):
    p = browser_page
    p.set_viewport_size({'width': 320, 'height': 740})
    p.get_by_role('button', name='Traditions', exact=True).click()
    expect(p.locator('#cards article')).to_have_count(9)
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    p.get_by_role('searchbox',name='Search activities').fill('Memory Minute')
    expect(p.locator('#cards article')).to_have_count(1)
    p.get_by_role('button', name='Surprise me').click()
    expect(p.locator('#detail h1')).to_have_text('Memory Minute')
    p.get_by_role('button', name='Back to discovery').click()
    expect(p.locator('#cards article')).to_have_count(1)
    p.get_by_role('button', name='Clear filters').click()
    expect(p.locator('#cards article')).to_have_count(50)


def test_empty_filters_and_recovery(browser_page):
    p = browser_page
    p.get_by_role('button', name='Games', exact=True).click()
    p.locator('#adjust').click()
    people=p.get_by_role('combobox', name='People', exact=True)
    for count in ('5','7','1'):
        people.select_option(count)
        expect(people).to_have_value(count)
    p.get_by_role('button', name='Find my experience').click()
    expect(p.locator('#surprise')).to_be_disabled()
    expect(p.locator('.pick-actions')).to_be_hidden()
    expect(p.locator('#cards .empty')).to_contain_text('1 person')
    expect(p.locator('#open-pick')).to_be_disabled()
    p.get_by_role('button', name='Clear filters').click()
    expect(p.locator('#cards article')).to_have_count(50)
    expect(p.get_by_role('button', name='Surprise me')).to_be_enabled()

def test_video_upload_in_create_form(browser_page,tmp_path):
    p=browser_page
    clip=tmp_path/'demo.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x64:r=24','-t','2','-c:v','libx264','-pix_fmt','yuv420p',str(clip)],check=True)
    p.locator('nav [data-page=create]').click()
    expect(p.get_by_role('heading',name='Video demonstration (optional)')).to_be_visible()
    p.get_by_label('Experience name').fill('Video workshop test')
    p.get_by_label('Describe it').fill('A simple activity to demonstrate our new game.')
    p.get_by_label('Instructions (one step per line)').fill('Choose a place to play.\nTake turns playing the game.')
    p.get_by_label('Safety and supervision notes').fill('Adult supervision is required.')
    p.get_by_label('Choose an optional video').set_input_files(str(clip))
    p.locator('#create-video-consent').check()
    p.get_by_role('button',name='Submit for review').click()
    expect(p.locator('#submit-status')).to_contain_text('Saved for review with your private video',timeout=90000)
    expect(p.locator('#draft-video video')).to_be_visible(timeout=10000)
    expect(p.get_by_label('Experience name')).to_have_value('Video workshop test')
    expect(p.get_by_label('Describe it')).to_have_value('A simple activity to demonstrate our new game.')
    expect(p.get_by_label('Instructions (one step per line)')).to_have_value('Choose a place to play.\nTake turns playing the game.')
    expect(p.get_by_label('Safety and supervision notes')).to_have_value('Adult supervision is required.')
    expect(p.locator('#preview-title')).to_have_text('Video workshop test')
    expect(p.get_by_label('Experience name')).to_be_disabled()
    expect(p.get_by_role('button',name='Submit for review')).to_be_hidden()
    p.get_by_role('button',name='My collection',exact=True).click()
    card=p.locator('article').filter(has=p.get_by_role('heading',name='Video workshop test'))
    card.get_by_role('button',name='Video demonstration').click()
    expect(card.locator('video')).to_be_visible(timeout=10000)
    p.get_by_role('button',name='Discover',exact=True).click()
    expect(p.get_by_role('heading',name='Video workshop test')).to_have_count(0)


def test_workshop_preview_and_validation(browser_page):
    p = browser_page
    p.set_viewport_size({'width': 1280, 'height': 880})
    p.locator('nav [data-page=create]').click()
    form = p.locator('#submission')
    form.locator('[name=title]').fill('<b>Treasure trail</b>')
    form.get_by_text('Adventure', exact=True).click()
    expect(p.locator('#preview-title')).to_have_text('<b>Treasure trail</b>')
    expect(p.locator('#preview-title b')).to_have_count(0)
    expect(p.locator('#preview-category')).to_have_text('Adventure')
    form.locator('[name=max_players]').fill('1')
    assert not form.locator('[name=max_players]').evaluate('e => e.validity.valid')
    form.locator('[name=steps]').fill('One line alone')
    assert not form.locator('[name=steps]').evaluate('e => e.validity.valid')
    p.set_viewport_size({'width': 320, 'height': 740})
    p.locator('nav [data-page=discover]').click()
    p.locator('nav [data-page=create]').click()
    p.locator('#card-preview summary').click()
    expect(p.locator('#preview-title')).to_have_text('Your experience name')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')


def test_workshop_link(browser_page, live_server):
    p = browser_page
    p.goto(live_server + '/?create')
    expect(p.locator('#idea-name')).to_be_visible()
    p.locator('#idea-name').fill('Keep local')
    expect(p).to_have_url(live_server + '/?create')
    p.locator('nav [data-page=discover]').click()
    expect(p).to_have_url(live_server + '/')


def fill_video_recovery_form(p, title):
    p.locator('nav [data-page=create]').click()
    p.get_by_label('Experience name').fill(title)
    p.get_by_label('Describe it').fill('A simple activity to demonstrate our new game.')
    p.get_by_label('Instructions (one step per line)').fill('Choose a place to play.\nTake turns playing the game.')
    p.get_by_label('Safety and supervision notes').fill('Adult supervision is required.')
    p.locator('#submission [name=minutes]').fill('25')
    p.locator('#submission [name=setting]').select_option('indoors')
    p.locator('#submission [name=materials][value=paper]').check()


def test_video_failure_keeps_form_and_retries_same_draft(browser_page, tmp_path, live_server):
    p=browser_page
    title='Keep my video details'
    fill_video_recovery_form(p,title)
    clip=tmp_path/'retry.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:s=64x64:r=24','-t','2','-c:v','libx264','-pix_fmt','yuv420p',str(clip)],check=True)
    p.get_by_label('Choose an optional video').set_input_files(str(clip))
    p.locator('#create-video-consent').check()
    failed=[]
    def fail_first(route):
        if route.request.method=='PUT' and not failed:
            failed.append(route.request.url)
            route.fulfill(status=422,json={'detail':'Test processing failure'})
        else:
            route.continue_()
    p.route('**/api/local/videos/*',fail_first)
    p.get_by_role('button',name='Submit for review').click()
    expect(p.locator('#submit-status')).to_contain_text('Video not saved: Test processing failure')
    expect(p.get_by_label('Experience name')).to_have_value(title)
    expect(p.locator('#submission [name=minutes]')).to_have_value('25')
    expect(p.locator('#submission [name=setting]')).to_have_value('indoors')
    expect(p.locator('#submission [name=materials][value=paper]')).to_be_checked()
    expect(p.locator('#create-video-file')).to_have_value(re.compile(r'retry\.mp4$'))
    before=[x for x in p.request.get(live_server+'/api/workshop').json()['pending'] if x['title']==title]
    assert len(before)==1
    p.get_by_role('button',name='Retry video upload').click()
    expect(p.locator('#submit-status')).to_contain_text('Saved for review with your private video',timeout=90000)
    expect(p.locator('#draft-video video')).to_be_visible(timeout=10000)
    after=[x for x in p.request.get(live_server+'/api/workshop').json()['pending'] if x['title']==title]
    assert [x['id'] for x in before]==[x['id'] for x in after]
    expect(p.get_by_label('Experience name')).to_have_value(title)
    p.get_by_role('button',name='Create another experience').click()
    expect(p.get_by_label('Experience name')).to_have_value('')
    expect(p.get_by_label('Experience name')).to_be_enabled()
    expect(p.locator('#create-video-file')).to_have_value('')
    expect(p.get_by_role('button',name='Submit for review')).to_be_visible()


def test_text_only_submission_preserves_form_until_new_creation(browser_page):
    p=browser_page
    fill_video_recovery_form(p,'Text only receipt')
    p.get_by_role('button',name='Submit for review').click()
    expect(p.locator('#submit-status')).to_contain_text('Saved for review')
    expect(p.get_by_label('Experience name')).to_have_value('Text only receipt')
    expect(p.get_by_label('Experience name')).to_be_disabled()
    expect(p.get_by_role('button',name='Submit for review')).to_be_hidden()
    p.get_by_role('button',name='Create another experience').click()
    expect(p.get_by_label('Experience name')).to_have_value('')
    expect(p.get_by_label('Experience name')).to_be_enabled()


def test_admin_reviews_and_creator_resubmits(browser_page,live_server):
    p=browser_page
    data={'title':'Admin review browser test','description':'A safe activity for a family to enjoy.','category':'game','setting':'indoors','mood':'playful','minutes':10,'min_players':2,'max_players':4,'materials':[],'steps':['Find a clear space.','Take turns playing.'],'safety':'Use adult supervision.'}
    response=p.request.post(live_server+'/api/experiences',data=data)
    assert response.status==201
    id=response.json()['id']
    p.goto(live_server+'/admin')
    expect(p.get_by_label('Admin password')).to_be_visible()
    p.get_by_label('Admin password').fill(ADMIN_TEST_PASSWORD)
    p.get_by_role('button',name='Sign in').click()
    card=p.locator('.review-card').filter(has=p.get_by_role('heading',name=data['title'],exact=True))
    expect(card).to_be_visible()
    expect(card.get_by_role('button',name='Approve & publish')).to_be_disabled()
    card.get_by_label('Review note / reason (required except for approval)').fill('Please make the instructions clearer.')
    card.get_by_role('button',name='Request changes').click()
    expect(card.locator('.review-status')).to_have_text('Needs changes')
    p.goto(live_server+'/')
    p.get_by_role('button',name='My collection',exact=True).click()
    draft=p.locator('article').filter(has=p.get_by_role('heading',name=data['title'],exact=True))
    expect(draft.get_by_text('Needs changes',exact=False)).to_be_visible()
    draft.get_by_role('button',name='Edit and resubmit').click()
    expect(p.get_by_label('Experience name')).to_have_value(data['title'])
    p.get_by_label('Describe it').fill('An improved activity with clear instructions for families.')
    p.get_by_role('button',name='Submit for review').click()
    expect(p.locator('#submit-status')).to_contain_text('Saved for review')
    p.goto(live_server+'/admin')
    card=p.locator('.review-card').filter(has=p.get_by_role('heading',name=data['title'],exact=True))
    expect(card.locator('.review-status')).to_have_text('Awaiting review')
    for checkbox in card.get_by_role('checkbox').all():checkbox.check()
    card.get_by_role('button',name='Approve & publish').click()
    expect(card.locator('.review-status')).to_have_text('Approved')
    assert p.request.get(live_server+'/api/experiences/'+id).status==200
    p.goto(live_server+'/')
    expect(p.get_by_role('heading',name=data['title'],exact=True)).to_be_visible()


def test_experience_dna_source_comparison_and_relevance_review(browser_page,live_server):
    p=browser_page
    p.goto(live_server+'/?experience=seated-kingdom')
    comparison=p.get_by_role('region',name='Reinvention comparison')
    expect(comparison.get_by_text('REINVENTED FROM',exact=True)).to_be_visible()
    expect(comparison.get_by_text('Cup Kingdom →',exact=True)).to_be_visible()
    expect(comparison.get_by_text('Its original video version is unknown.',exact=False)).to_be_visible()
    comparison.locator('summary').click()
    expect(comparison.get_by_role('heading',name='Source instructions')).to_be_visible()
    expect(p.locator('#detail .lineage')).not_to_have_attribute('open','')
    p.locator('#detail .lineage summary').click()
    tree=p.get_by_role('list',name='Experience family tree')
    expect(tree.get_by_role('button',name='Seated Kingdom')).to_have_attribute('aria-current','true')
    comparison.get_by_role('button',name='Cup Kingdom →').click()
    expect(p.locator('#detail h1')).to_have_text('Cup Kingdom')
    p.get_by_role('button',name='Reinvent this').click()
    expect(p.get_by_role('region',name='Remix source')).to_contain_text('Reinventing Cup Kingdom')
    p.get_by_label('Experience name').fill('DNA branch browser test')
    p.get_by_label('What did you change?').fill('Added paper targets for the game.')
    p.get_by_role('button',name='Submit for review').click()
    expect(p.locator('#submit-status')).to_contain_text('Saved for review')
    p.goto(live_server+'/admin')
    p.get_by_label('Admin password').fill(ADMIN_TEST_PASSWORD)
    p.get_by_role('button',name='Sign in').click()
    card=p.locator('.review-card').filter(has=p.get_by_role('heading',name='DNA branch browser test',exact=True))
    expect(card.get_by_role('region',name='Reinvention comparison')).to_be_visible()
    relevance=card.get_by_label('I compared the source and the claimed changes, and confirm this is a relevant reinvention.')
    for checkbox in card.get_by_role('checkbox').all():checkbox.check()
    relevance.uncheck()
    expect(card.get_by_role('button',name='Approve & publish')).to_be_disabled()
    relevance.check()
    card.get_by_role('button',name='Approve & publish').click()
    expect(card.locator('.review-status')).to_have_text('Approved')


@pytest.fixture(scope='module')
def account_server(tmp_path_factory):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env=os.environ|{'UNORDINARY_DB':str(tmp_path_factory.mktemp('household-browser')/'test.sqlite'),'UNORDINARY_ADMIN_PASSWORD':ADMIN_TEST_PASSWORD,'UNORDINARY_HOUSEHOLD_AUTH':'1'}
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],env=env,cwd=Path(__file__).parents[1],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    url=f'http://127.0.0.1:{port}'
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(url+'/api/health',timeout=.2) as r:
                    if r.status==200:break
            except OSError:time.sleep(.1)
        else:pytest.fail('Account server did not start')
        yield url
    finally:
        proc.terminate();proc.wait(timeout=10)

def test_household_sign_in_and_repeated_play_journal(account_server):
    password=secrets.token_urlsafe(20)
    with sync_playwright() as playwright:
        exe=os.getenv('CHROMIUM_PATH')
        if not exe and not Path(playwright.chromium.executable_path).is_file():exe=shutil.which('chromium')
        browser=playwright.chromium.launch(headless=True,**({'executable_path':exe} if exe else {}))
        try:
            p=browser.new_page(viewport={'width':390,'height':844})
            p.goto(account_server+'/admin')
            p.get_by_label('Admin password').fill(ADMIN_TEST_PASSWORD)
            p.get_by_role('button',name='Sign in').click()
            p.get_by_label('New household username').fill('pilot-family')
            p.get_by_label('New household password').fill(password)
            p.get_by_label('I confirm this is an adult household manager account.').check()
            p.get_by_role('button',name='Create household').click()
            expect(p.locator('#household-status')).to_contain_text('Created pilot-family')
            p.goto(account_server+'/')
            expect(p).to_have_url(account_server+'/account')
            p.get_by_label('Household username',exact=True).fill('pilot-family')
            p.get_by_label('Household password').fill(password)
            p.get_by_role('button',name='Sign in').click()
            expect(p.locator('#household-nav')).to_contain_text('pilot-family')
            for width in (320, 390, 1200):
                p.set_viewport_size({'width':width,'height':844})
                expect(p.locator('#household-nav .house-name')).to_be_visible()
                assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
            p.set_viewport_size({'width':390,'height':844})
            search=p.get_by_role('searchbox',name='Search activities')
            search.fill('Cup Kingdom')
            expect(p.locator('#cards').get_by_role('heading',name='Cup Kingdom',exact=True)).to_be_visible()
            search.clear()
            p.goto(account_server+'/?experience=cup-kingdom')
            expect(p.locator('.ready .notice')).to_be_visible()
            assert p.evaluate("document.querySelector('.ready').compareDocumentPosition(document.querySelector('.after-play')) & 4")
            for width in (320,390,1280):
                p.set_viewport_size({'width':width,'height':900})
                assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
                if folder:=os.getenv('FIVE_REVIEW'):
                    p.evaluate('document.fonts.ready')
                    p.evaluate('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))')
                    p.screenshot(path=Path(folder)/f'ready-{width}.png')
            p.set_viewport_size({'width':390,'height':844})
            p.get_by_role('button',name='Played it').click()
            p.get_by_label('Reflection (optional)').fill('We played after dinner.')
            p.get_by_role('button',name='Save play session').click()
            expect(p.locator('#play-status')).to_contain_text('Play session saved')
            expect(p.get_by_label('What rule did your kid change?')).to_be_visible()
            if folder:=os.getenv('FIVE_REVIEW'):
                p.locator('.after-play').evaluate("e=>e.scrollIntoView({block:'center'})")
                p.screenshot(path=Path(folder)/'after.png')
            p.reload()
            expect(p.locator('.last-note')).to_contain_text('We played after dinner.')
            p.get_by_role('button',name='Stopped early').click()
            p.get_by_role('button',name='Save play session').click()
            expect(p.locator('#play-status')).to_contain_text('Play session saved')
            p.get_by_role('button',name='My collection',exact=True).click()
            p.get_by_role('button',name='Library',exact=True).click()
            journal=p.get_by_role('region',name='Private experience journal')
            expect(journal.locator('.journal-entry')).to_have_count(2)
            expect(journal.get_by_text('We played after dinner.')).to_be_visible()
            expect(journal).to_contain_text('Stopped')
            library=p.locator('.household-library')
            expect(library.locator('.activity')).to_have_count(1)
            for width in (320,390,1200):
                p.set_viewport_size({'width':width,'height':900})
                assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
                if width==320:
                    library.get_by_role('button',name='Jump to journal').press('Enter')
                    expect(library.locator('.library-memories')).to_be_focused()
                    p.evaluate('document.activeElement.blur(); window.scrollTo(0,0)')
                if width==1200:
                    assert journal.bounding_box()['x'] > library.locator('.activity').bounding_box()['x']
                if folder:=os.getenv('JOURNAL_REVIEW'):
                    p.screenshot(path=Path(folder)/f'library-{width}.png')
            library.get_by_role('button',name='Discover activities').click()
            expect(p.locator('#discover')).to_be_visible()
            p.get_by_role('button',name='Save Mirror Makers',exact=True).click()
            expect(p.get_by_role('button',name='Save Mirror Makers',exact=True)).to_have_attribute('aria-pressed','true')
            p.get_by_role('button',name='My collection',exact=True).click()
            expect(library.locator('.activity')).to_have_count(2)
            expect(library.get_by_role('button',name='Discover activities')).to_have_count(0)
            p.locator('#household-nav').click()
            p.get_by_role('button',name='Sign out').click()
            expect(p.get_by_label('Household username',exact=True)).to_be_visible()
            p.goto(account_server+'/')
            expect(p).to_have_url(account_server+'/account')
        finally:browser.close()


def test_discover_search_and_reset(browser_page, live_server):
    p = browser_page
    search = p.get_by_role('searchbox', name='Search activities')
    # A prior moderation journey can add a matching remix to this catalog.
    catalog = p.request.get(live_server + '/api/experiences').json()
    titles = [x['title'] for x in catalog if 'soft ball' in x['materials']]
    assert {'Cup Kingdom', 'Seated Kingdom'} <= set(titles)
    search.fill('  SOFT BALL  ')
    expect(p.locator('#cards h3')).to_have_text(titles)
    p.get_by_role('button', name='Adventures', exact=True).click()
    expect(p.locator('#surprise')).to_be_disabled()
    p.get_by_role('button', name='Clear filters').click()
    expect(search).to_have_value('')
    expect(p.locator('#cards article')).to_have_count(len(catalog))
    p.locator('#adjust').click()
    p.locator('#materials-picker summary').click()
    p.keyboard.press('Escape')
    expect(p.locator('#materials-picker summary')).to_be_focused()
    expect(p.locator('#filter-materials')).to_be_hidden()


def test_admin_assisted_recovery(account_server):
    password=secrets.token_urlsafe(20)
    with sync_playwright() as playwright:
        exe=os.getenv('CHROMIUM_PATH')
        if not exe and not Path(playwright.chromium.executable_path).is_file():exe=shutil.which('chromium')
        browser=playwright.chromium.launch(headless=True,**({'executable_path':exe} if exe else {}))
        try:
            p=browser.new_page(viewport={'width':390,'height':844})
            p.goto(account_server+'/admin')
            p.get_by_label('Admin password').fill(ADMIN_TEST_PASSWORD)
            p.get_by_role('button',name='Sign in').click()
            p.get_by_label('New household username').fill('recovery-test')
            p.get_by_label('New household password').fill(password)
            p.get_by_label('I confirm this is an adult household manager account.').check()
            p.get_by_role('button',name='Create household').click()
            expect(p.locator('#household-status')).to_contain_text('Created recovery-test')
            p.once('dialog',lambda dialog:dialog.accept())
            p.locator('#household-list li').filter(has_text='recovery-test').get_by_role('button',name='Issue reset code').click()
            code=p.get_by_label('Private reset code for recovery-test').input_value()
            p.goto(account_server+'/account')
            p.locator('#forgot').click()
            p.get_by_label('Account name').fill('recovery-test')
            p.get_by_label('One-time reset code').fill(code)
            new=secrets.token_urlsafe(24)
            p.get_by_label('New password',exact=True).fill(new)
            p.get_by_label('Confirm new password').fill(new)
            p.get_by_role('button',name='Reset password').click()
            expect(p.locator('#account-status')).to_contain_text('Password updated')
            p.get_by_label('Household password').fill(new)
            p.get_by_role('button',name='Sign in').click()
            expect(p.locator('#household-nav')).to_contain_text('recovery-test')
        finally:
            browser.close()


def test_personalized_discovery_and_no_match(account_server):
    password=secrets.token_urlsafe(20)
    with sync_playwright() as playwright:
        exe=os.getenv('CHROMIUM_PATH')
        if not exe and not Path(playwright.chromium.executable_path).is_file():exe=shutil.which('chromium')
        browser=playwright.chromium.launch(headless=True,**({'executable_path':exe} if exe else {}))
        try:
            p=browser.new_page(viewport={'width':390,'height':844})
            p.goto(account_server+'/admin')
            p.get_by_label('Admin password').fill(ADMIN_TEST_PASSWORD)
            p.get_by_role('button',name='Sign in').click()
            p.get_by_label('New household username').fill('discovery-family')
            p.get_by_label('New household password').fill(password)
            p.get_by_label('I confirm this is an adult household manager account.').check()
            p.get_by_role('button',name='Create household').click()
            expect(p.locator('#household-status')).to_contain_text('Created discovery-family')
            p.goto(account_server+'/account')
            p.get_by_label('Household username',exact=True).fill('discovery-family')
            p.get_by_label('Household password').fill(password)
            p.get_by_role('button',name='Sign in').click()
            expect(p.locator('#today-pick')).to_contain_text('EDITORIAL PICK')
            daily=p.request.get(account_server+'/api/household/discovery').json()['recommendation']
            expect(p.locator('.pick-name')).to_have_text(daily['experience']['title'])
            expect(p.locator('.pick-facts')).to_contain_text(str(daily['total_minutes'])+' min total')
            for width in (320,390,1280):
                p.set_viewport_size({'width':width,'height':844})
                assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert p.locator('#open-pick').bounding_box()['y']<800
                if folder:=os.getenv('FIVE_REVIEW'):
                    p.screenshot(path=Path(folder)/f'discover-{width}.png')
            p.set_viewport_size({'width':390,'height':844})
            p.get_by_role('button',name='Household defaults',exact=True).click()
            prefs=p.locator('#preferences-form')
            prefs.get_by_label('5–8 years',exact=True).check()
            prefs.get_by_label('9–12 years',exact=True).check()
            prefs.get_by_label('Total time available (minutes)').fill('20')
            prefs.get_by_label('Preferred setting').select_option('indoors')
            prefs.get_by_label('cups',exact=True).check()
            prefs.get_by_label('soft ball',exact=True).check()
            prefs.get_by_label('Only experiences with a seated-play option').check()
            prefs.get_by_label('Physical games',exact=True).check()
            prefs.get_by_role('button',name='Save preferences').click()
            expect(p.locator('#today-pick')).to_contain_text('PICKED FOR YOUR HOUSEHOLD')
            expect(p.locator('#today-pick')).to_contain_text('Seated option')
            expect(p.locator('.pick-why')).to_contain_text('Fits 3 players')
            p.reload()
            expect(p.get_by_role('button',name='Household defaults')).to_be_visible()
            expect(p.locator('#today-pick')).to_contain_text('PICKED FOR YOUR HOUSEHOLD')
            p.get_by_role('button',name='Household defaults').click()
            expect(prefs.get_by_label('5–8 years',exact=True)).to_be_checked()
            expect(prefs.get_by_label('Only experiences with a seated-play option')).to_be_checked()
            prefs.get_by_label('Usual group size').fill('20')
            prefs.get_by_label('Total time available (minutes)').fill('5')
            prefs.get_by_role('button',name='Save preferences').click()
            expect(p.locator('#today-pick')).to_contain_text('No experience matches')
            expect(p.locator('#surprise')).to_be_disabled()
            p.get_by_role('button',name='Household defaults').click()
            prefs.get_by_role('button',name='Clear preferences').click()
            expect(p.locator('#today-pick')).to_contain_text('EDITORIAL PICK')
            expect(p.locator('#surprise')).to_be_enabled()
            for width in (320,390,1280):
                p.set_viewport_size({'width':width,'height':844})
                assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
            p.locator('#open-pick').click()
            expect(p.get_by_role('heading',name='Is this right for us?')).to_be_visible()
            expect(p.locator('#detail h1')).to_have_text(daily['experience']['title'])
            p.get_by_role('button',name='Back to discovery').click()
            expect(p.locator('#open-pick')).to_be_focused()
        finally:browser.close()

def test_suitability_filter_intersects_existing_constraints(browser_page):
    p=browser_page
    p.locator('#adjust').click()
    p.locator('#filter .suitability-filter summary').click()
    p.get_by_label('Suggested age group').select_option('5-8')
    p.get_by_label('Seated-play option',exact=True).check()
    p.get_by_label('Preparation limit').select_option('5')
    p.locator('#materials-picker summary').click()
    p.locator('#filter-materials').get_by_label('cups',exact=True).check()
    p.locator('#filter-materials').get_by_label('soft ball',exact=True).check()
    p.get_by_role('button',name='Find my experience').click()
    expect(p.locator('#cards').get_by_role('heading',name='Seated Kingdom',exact=True)).to_be_visible()
    expect(p.locator('#cards').get_by_role('heading',name='Cup Kingdom',exact=True)).to_have_count(0)
    p.get_by_role('searchbox',name='Search activities').fill('soft ball')
    expect(p.locator('#cards h3')).to_have_text(['Seated Kingdom','Rolling Post Office'])


def test_stale_tab_cannot_save_to_another_household(account_server):
    password=secrets.token_urlsafe(20)
    with sync_playwright() as playwright:
        exe=os.getenv('CHROMIUM_PATH')
        if not exe and not Path(playwright.chromium.executable_path).is_file():exe=shutil.which('chromium')
        browser=playwright.chromium.launch(headless=True,**({'executable_path':exe} if exe else {}))
        try:
            ctx=browser.new_context(viewport={'width':390,'height':844})
            api=ctx.request
            assert api.post(account_server+'/api/admin/login',data={'password':ADMIN_TEST_PASSWORD}).ok
            for name in ('stale-first','stale-second'):
                assert api.post(account_server+'/api/admin/households',data={'username':name,'password':password,'adult_confirmed':True}).ok
            assert api.post(account_server+'/api/household/login',data={'username':'stale-first','password':password}).ok
            p=ctx.new_page();p.goto(account_server+'/')
            expect(p.locator('#household-nav')).to_contain_text('stale-first')
            p.get_by_role('button',name='Household defaults',exact=True).click()
            prefs=p.locator('#preferences-form')
            prefs.get_by_label('Usual group size').fill('4')
            # Change the shared browser cookie through a second view/API context.
            assert api.post(account_server+'/api/household/login',data={'username':'stale-second','password':password}).ok
            prefs.get_by_role('button',name='Save preferences').click()
            expect(p.get_by_role('heading',name='Household changed')).to_be_visible()
            assert api.get(account_server+'/api/household/discovery').json()['preferences'] is None
        finally:browser.close()

def test_preference_refresh_during_save_does_not_overwrite_editor(account_server):
    password=secrets.token_urlsafe(20)
    with sync_playwright() as playwright:
        exe=os.getenv('CHROMIUM_PATH')
        if not exe and not Path(playwright.chromium.executable_path).is_file():exe=shutil.which('chromium')
        browser=playwright.chromium.launch(headless=True,**({'executable_path':exe} if exe else {}))
        try:
            ctx=browser.new_context(viewport={'width':390,'height':844})
            api=ctx.request
            assert api.post(account_server+'/api/admin/login',data={'password':ADMIN_TEST_PASSWORD}).ok
            assert api.post(account_server+'/api/admin/households',data={'username':'preference-race','password':password,'adult_confirmed':True}).ok
            assert api.post(account_server+'/api/household/login',data={'username':'preference-race','password':password}).ok
            p=ctx.new_page();p.goto(account_server+'/')
            expect(p.locator('#today-pick')).to_contain_text('EDITORIAL PICK')
            delayed=[]
            p.route('**/api/household/preferences',lambda route:delayed.append(route))
            p.get_by_role('button',name='Household defaults',exact=True).click()
            prefs=p.locator('#preferences-form')
            prefs.get_by_label('Usual group size').fill('4')
            prefs.get_by_role('button',name='Save preferences').click()
            expect(prefs.get_by_role('button',name='Save preferences')).to_be_disabled()
            for _ in range(40):
                if delayed:break
                p.wait_for_timeout(25)
            assert delayed
            p.get_by_role('button',name='Discover',exact=True).click()
            expect(p.locator('#cards article').first).to_be_visible()
            delayed[0].continue_()
            expect(p.locator('#today-pick')).to_contain_text('PICKED FOR YOUR HOUSEHOLD')
            expect(prefs).to_be_hidden()
            assert api.get(account_server+'/api/household/discovery').json()['preferences']['players']==4
        finally:browser.close()


def test_new_editorial_activity_search_and_reinvent(browser_page):
    p=browser_page
    search=p.get_by_role('searchbox',name='Search activities')
    search.fill('Cardboard Constellations')
    expect(p.locator('#cards h3')).to_have_text(['Cardboard Constellations'])
    p.get_by_role('button',name='View experience Cardboard Constellations').click()
    expect(p.locator('#detail h1')).to_have_text('Cardboard Constellations')
    expect(p.get_by_role('heading',name='Is this right for us?')).to_be_visible()
    p.get_by_role('button',name='Save for later').click()
    expect(p.get_by_role('button',name='Remove from saved')).to_be_visible()
    p.get_by_role('button',name='Reinvent this').click()
    expect(p.get_by_label('Experience name')).to_have_value('')
    expect(p.get_by_label('Describe it')).to_have_value('Make an imaginary night sky on clean flat cardboard.')
    expect(p.get_by_label('What did you change?')).to_be_visible()


def test_quick_collections_sort_and_back_preserve_filters(browser_page,live_server):
    p=browser_page
    catalog=p.request.get(live_server+'/api/experiences').json()
    expected=[x for x in catalog if x['category']=='tradition' and x['suitability'] is not None
              and x['minutes']+x['suitability']['prep_minutes']<=10]
    p.locator('[data-collection=quick]').click()
    expect(p.locator('[data-collection=quick]')).to_have_attribute('aria-pressed','true')
    p.get_by_role('button',name='Traditions',exact=True).click()
    p.get_by_role('combobox',name='Sort activities').select_option('shortest')
    expected.sort(key=lambda x:x['minutes']+x['suitability']['prep_minutes'])
    expect(p.locator('#cards h3')).to_have_text([x['title'] for x in expected])
    expect(p.locator('#result-count')).to_have_text(str(len(expected)))
    p.get_by_role('searchbox',name='Search activities').fill('Memory Minute')
    p.get_by_role('button',name='View experience Memory Minute').click()
    expect(p.locator('#detail h1')).to_have_text('Memory Minute')
    p.get_by_role('button',name='Back to discovery').click()
    expect(p.locator('[data-collection=quick]')).to_have_attribute('aria-pressed','true')
    expect(p.get_by_role('combobox',name='Sort activities')).to_have_value('shortest')
    expect(p.get_by_role('searchbox',name='Search activities')).to_have_value('Memory Minute')
    expect(p.locator('#cards h3')).to_have_text(['Memory Minute'])
    p.get_by_role('button',name='Clear filters').click()
    expect(p.locator('#cards article')).to_have_count(len(catalog))
    expect(p.locator('[data-collection=quick]')).to_have_attribute('aria-pressed','false')
    for width in (320,390,1280):
        p.set_viewport_size({'width':width,'height':844})
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')

def test_quick_save_survives_late_summary_and_updates_detail(browser_page,live_server):
    p=browser_page
    endpoint=live_server+'/api/experiences/mirror-makers/saved'
    assert p.request.delete(endpoint).ok
    p.reload()
    bookmark=p.get_by_role('button',name='Save Mirror Makers',exact=True)
    expect(bookmark).to_have_attribute('aria-pressed','false')
    expect(bookmark).to_be_enabled()
    stale=p.request.get(live_server+'/api/discovery/summary').json()
    bookmark.evaluate("element => element.setAttribute('data-before-refresh','yes')")
    delayed=[]
    p.route('**/api/discovery/summary',lambda route:delayed.append(route))
    p.get_by_role('button',name='Discover',exact=True).click()
    for _ in range(40):
        if delayed:break
        p.wait_for_timeout(25)
    assert delayed
    bookmark.click()
    expect(bookmark).to_have_attribute('aria-pressed','true')
    expect(p.locator('#discover')).to_be_visible()
    expect(p.locator('#detail')).to_be_hidden()
    delayed[0].fulfill(json=stale)
    p.unroute('**/api/discovery/summary')
    expect(p.locator('[data-before-refresh=yes]')).to_have_count(0)
    expect(bookmark).to_have_attribute('aria-pressed','true')
    p.get_by_role('button',name='View experience Mirror Makers').click()
    expect(p.get_by_role('button',name='Remove from saved',exact=True)).to_be_visible()
    p.get_by_role('button',name='Remove from saved',exact=True).click()
    expect(p.get_by_role('button',name='Save for later')).to_be_visible()
    p.get_by_role('button',name='Back to discovery').click()
    expect(bookmark).to_have_attribute('aria-pressed','false')
    assert 'mirror-makers' not in p.request.get(live_server+'/api/discovery/summary').json()['saved_ids']

def test_quick_save_failure_does_not_change_confirmed_state(browser_page,live_server):
    p=browser_page
    endpoint=live_server+'/api/experiences/shape-switch/saved'
    assert p.request.delete(endpoint).ok
    p.reload()
    bookmark=p.get_by_role('button',name='Save Shape Switch',exact=True)
    expect(bookmark).to_be_enabled()
    p.route('**/api/experiences/shape-switch/saved',lambda route:route.fulfill(status=503,json={'detail':'Synthetic save failure'}))
    bookmark.click()
    expect(p.locator('#browse-status')).to_contain_text('Synthetic save failure')
    expect(bookmark).to_have_attribute('aria-pressed','false')
    expect(bookmark).to_be_enabled()
    p.unroute('**/api/experiences/shape-switch/saved')
    bookmark.click()
    expect(bookmark).to_have_attribute('aria-pressed','true')
    bookmark.click()
    expect(bookmark).to_have_attribute('aria-pressed','false')


def test_discovery_invitation_layout(browser_page):
    p = browser_page
    search = p.get_by_role('searchbox', name='Search activities')
    search.fill('familiar outdoor surfaces')
    card = p.locator('#cards article').first
    expect(card.locator('h3')).to_have_text('Shadow Safari')
    expect(card.locator('.card-description')).to_contain_text('creatures')
    search.fill('')
    for width in (320, 390, 820, 1360):
        p.set_viewport_size({'width': width, 'height': 900})
        assert p.locator('#cards').evaluate('el => el.scrollWidth <= el.clientWidth')
        assert p.locator('#cards article').evaluate_all(
            'cards => cards.every(c => c.scrollWidth <= c.clientWidth)')
    card = p.locator('#cards article').filter(has_text='Shadow Safari').first
    card.scroll_into_view_if_needed()
    heading = card.locator('h3').bounding_box()
    p.mouse.click(heading['x'] + 10, heading['y'] + 10)
    expect(p.locator('#detail')).to_contain_text('familiar outdoor surfaces')


@pytest.fixture
def creator(account_server):
    with sync_playwright() as playwright:
        exe=os.getenv('CHROMIUM_PATH')
        if not exe and not Path(playwright.chromium.executable_path).is_file():
            exe=shutil.which('chromium')
        browser=playwright.chromium.launch(headless=True,**({'executable_path':exe} if exe else {}))
        try:
            p=browser.new_page(viewport={'width':390,'height':844})
            p.set_default_timeout(4500)
            api=p.request
            password=secrets.token_urlsafe(20)
            username='writer-'+secrets.token_hex(4)
            assert api.post(account_server+'/api/admin/login',data={'password':ADMIN_TEST_PASSWORD}).ok
            assert api.post(account_server+'/api/admin/households',data={'username':username,'password':password,'adult_confirmed':True}).ok
            p.context.clear_cookies()
            assert api.post(account_server+'/api/household/login',data={'username':username,'password':password}).ok
            p.goto(account_server+'/?create')
            expect(p.locator('#idea-new')).to_be_visible()
            yield p
        finally:
            browser.close()


def test_guided_reinvention_and_comparison(creator):
    p=creator
    for width in (320,1200):
        p.set_viewport_size({'width':width,'height':900})
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if folder:=os.getenv('CREATION_REVIEW'):
            p.evaluate('document.fonts.ready')
            p.evaluate("Promise.all([...document.querySelectorAll('.idea-options img')].map(im=>im.decode()))")
            p.screenshot(path=Path(folder)/f'home-{width}.png')
    p.locator('#idea-remix').click()
    p.locator('#source-search').fill('Cup Kingdom')
    p.locator('#source-list button').first.click()
    p.get_by_label('Objective',exact=True).check()
    p.get_by_label('Experience name').fill('The Kingdom Rescue')
    p.locator('#idea-next').click()
    p.locator('#idea-next').click()
    p.get_by_label('What did you change?').fill('Keep the kingdom standing instead.')
    p.locator('#idea-next').click()
    expect(p.locator('#guide-hint')).to_contain_text('new name alone')
    p.locator('#idea-back').click()
    p.locator('#idea-back').click()
    p.locator('#idea-description').fill('Roll the ball between the towers without disturbing the kingdom.')
    p.locator('#idea-next').click()
    p.locator('#idea-next').click()
    p.locator('textarea[name=steps]').fill('Arrange two cup towers.\nRoll between them without knocking either down.')
    p.locator('#idea-next').click()
    expect(p.locator('#trial-plan')).to_contain_text('Roll between them')
    for width in (320,1200):
        p.set_viewport_size({'width':width,'height':940})
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if folder:=os.getenv('CREATION_REVIEW'):
            p.locator('#guide-progress').evaluate("el=>el.scrollIntoView()")
            p.screenshot(path=Path(folder)/f'trial-{width}.png')
    expect(p.locator('#submission [type=submit]')).to_be_hidden()
    p.locator('#trial-worked').click()
    expect(p.locator('#idea-review')).to_contain_text('Cup Kingdom')
    expect(p.locator('#idea-review')).to_contain_text('Roll between them')
    expect(p.locator('#save-state')).to_have_text('Saved privately')
    p.reload()
    p.locator('#idea-list').get_by_text('Resume').click()
    expect(p.locator('#idea-review')).to_contain_text('Keep the kingdom standing')
    for width in (320,1200):
        p.set_viewport_size({'width':width,'height':900})
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if folder:=os.getenv('CREATION_REVIEW'):
            p.locator('#idea-review').evaluate("el => el.scrollIntoView({block:'start'})")
            p.screenshot(path=Path(folder)/f'review-{width}.png')
    p.locator('#submission [type=submit]').click()
    expect(p.locator('#submit-status')).to_contain_text('Saved for review')
    p.locator('nav [data-page=create]').click()
    expect(p.locator('#idea-list')).to_contain_text('as you write')


def test_guided_original_save_retry_and_return(creator,account_server):
    p=creator
    p.locator('#idea-new').click()
    p.locator('#idea-next').click()
    expect(p.locator('#idea-name')).to_be_visible()
    p.route('**/api/household/drafts/*',lambda route:route.fulfill(status=503,json={'detail':'Try again later.'}))
    p.locator('#idea-name').fill('Cloud library')
    expect(p.locator('#save-state')).to_contain_text('Unsaved')
    p.unroute('**/api/household/drafts/*')
    p.locator('#idea-retry').click()
    expect(p.locator('#save-state')).to_have_text('Saved privately')
    p.locator('#idea-description').fill('Invent a book for each cloud.')
    p.locator('nav [data-page=discover]').click()
    expect(p.locator('#cards article').first).to_be_visible()
    p.locator('nav [data-page=create]').click()
    p.get_by_role('button',name='Resume',exact=True).click()
    expect(p.locator('#idea-description')).to_have_value('Invent a book for each cloud.')
    p.locator('#idea-next').click()
    p.locator('#idea-next').click()
    p.locator('textarea[name=steps]').fill('Imagine a cloud.\nInvent a title for it.')
    p.locator('textarea[name=safety]').fill('Sit with an adult indoors.')
    p.locator('#idea-next').click()
    expect(p.locator('#trial-plan')).to_contain_text('Imagine a cloud.')
    p.locator('#trial-later').click()
    p.get_by_role('button',name='Resume',exact=True).click()
    p.locator('#trial-change').click()
    expect(p.locator('#trial-result')).to_contain_text('Saved privately')
    p.locator('#idea-back').click()
    p.locator('textarea[name=steps]').fill('Imagine a cloud.\nInvent a funny title for it.')
    p.locator('#idea-next').click()
    p.locator('#trial-worked').click()
    expect(p.locator('#idea-review')).to_contain_text('Cloud library')
    p.locator('#submission [type=submit]').click()
    expect(p.locator('#submit-status')).to_contain_text('Saved for review')
    assert p.request.get(account_server+'/api/household/drafts').json()==[]
    p.goto(account_server+'/admin')
    p.get_by_label('Admin password').fill(ADMIN_TEST_PASSWORD)
    p.get_by_role('button',name='Sign in').click()
    card=p.locator('.review-card').filter(has_text='Cloud library')
    expect(card.locator('.trial-summary')).to_contain_text('Adult reported')
    for box in card.get_by_role('checkbox').all():
        box.check()
    approval=card.get_by_role('button',name='Approve & publish')
    expect(approval).to_be_enabled()
    card.get_by_label('I reviewed the adult',exact=False).uncheck()
    expect(approval).to_be_disabled()
    if folder:=os.getenv('CREATION_REVIEW'):
        card.screenshot(path=Path(folder)/'moderation.png')


def test_guided_detail_entry_and_discard(creator):
    p=creator
    p.get_by_role('button',name='My collection').click()
    p.get_by_role('button',name='Homecomings',exact=True).click()
    p.get_by_role('button',name='Go to my ideas').click()
    expect(p.get_by_role('button',name='My ideas',exact=True)).to_have_attribute('aria-pressed','true')
    p.locator('nav [data-page=discover]').click()
    p.locator('#cards [data-open-id=cup-kingdom]').click()
    expect(p.get_by_role('button',name='Send to another household')).to_have_count(0)
    p.get_by_role('button',name='Did you change a rule?').click()
    p.get_by_role('button',name='Open full editor').click()
    expect(p.locator('#remix-source')).to_contain_text('Reinventing Cup Kingdom')
    p.get_by_label('Rules',exact=True).check()
    p.locator('#idea-name').fill('Practice round')
    p.locator('#idea-exit').click()
    expect(p.locator('#idea-list')).to_contain_text('Practice round')
    p.once('dialog',lambda dialog:dialog.accept())
    p.locator('#idea-list').get_by_text('Discard').click()
    expect(p.locator('#idea-list')).to_contain_text('as you write')
    p.reload()
    expect(p.locator('#idea-list')).not_to_contain_text('Practice round')


def test_travel_between_adults(creator,account_server):
    p=creator
    api=p.request
    base=account_server+'/api'
    p.goto(account_server+'/?experience=cup-kingdom')
    p.get_by_role('button',name='Played it').click()
    p.get_by_role('button',name='Save play session').click()
    p.get_by_label('What rule did your kid change?').fill('Each player gets two rolls.')
    p.get_by_role('button',name='Save our version').click()
    p.get_by_role('button',name='Develop our version').click()
    p.get_by_label('Rules',exact=True).check()
    p.locator('#idea-name').fill('Two-Roll Cup Kingdom')
    p.locator('#idea-next').click()
    p.locator('#idea-next').click()
    p.locator('textarea[name=steps]').fill('Build a small cup tower.\nGive each player two rolls to topple it.')
    p.locator('#idea-next').click()
    p.locator('#trial-worked').click()
    p.locator('#submission [type=submit]').click()
    expect(p.locator('#submit-status')).to_contain_text('Saved for review')
    assert api.post(base+'/admin/login',data={'password':ADMIN_TEST_PASSWORD}).ok
    submission=next(x for x in api.get(base+'/admin/submissions').json() if x['title']=='Two-Roll Cup Kingdom')
    root=submission['id']
    checks=dict(version=0,action='approve',privacy_checked=True,safety_checked=True,video_checked=True,
                relationship_checked=True,trial_checked=True,source_token=submission['origin']['source_token'])
    assert api.post(base+'/admin/submissions/'+root+'/decision',data=checks).ok
    data=api.get(base+'/experiences/'+root).json()
    password=secrets.token_urlsafe(20)
    receiver='travel-'+secrets.token_hex(3)
    assert api.post(base+'/admin/households',data={'username':receiver,'password':password,'adult_confirmed':True}).ok
    p.goto(account_server+'/?experience='+root)
    p.get_by_role('button',name='Send to another household').click()
    code=p.get_by_label('One-use invitation code').input_value()
    assert len(code)==24 and code not in p.url
    for width in (320,390):
        p.set_viewport_size({'width':width,'height':900})
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    if folder:=os.getenv('PILOT_REVIEW'):
        p.locator('.journey-code').screenshot(path=Path(folder)/'invitation.png',
            mask=[p.get_by_label('One-use invitation code')],mask_color='#d9d2f2')
    p.evaluate("Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{window.copied=text}}})")
    p.get_by_role('button',name='Copy invitation').click()
    invitation=p.evaluate("window.copied")
    assert invitation.endswith(code) and 'Receive an experience' in invitation and data['title'] in invitation
    p.evaluate("() => { navigator.clipboard.writeText=async()=>{throw Error('blocked')} }")
    p.get_by_role('button',name='Copy invitation').click()
    expect(p.get_by_label('Invitation to copy manually')).to_have_value(invitation)
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    original_cookies=p.context.cookies()
    p.get_by_role('button',name='My collection').click()
    route=p.locator('.route-card')
    expect(route.locator('.route-preview-stop')).to_have_count(1)
    expect(route).to_contain_text('Waiting for its first creative twist')
    expect(route.locator('progress')).to_have_count(0)
    expect(route.locator('.route-preview button')).to_have_count(1)
    for width in (320,1200,390):
        p.set_viewport_size({'width':width,'height':900})
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if folder:=os.getenv('JOURNAL_REVIEW'):
            p.screenshot(path=Path(folder)/f'journeys-{width}.png')
    p.context.clear_cookies()
    assert api.post(base+'/household/login',data={'username':receiver,'password':password}).ok
    p.goto(account_server+'/')
    p.get_by_role('button',name='My collection').click()
    p.locator('.receive-journey summary').click()
    p.get_by_label('Invitation code').fill(invitation)
    p.get_by_text('Preview invitation',exact=True).click()
    expect(p.locator('.receive-journey')).to_contain_text(data['safety'])
    p.get_by_text('Accept journey',exact=True).click()
    p.get_by_role('button',name='Open activity').click()
    p.get_by_role('button',name='Stopped early').click()
    share_play=p.get_by_label('Let the other family know we played')
    expect(share_play).to_be_hidden()
    p.get_by_role('button',name='Save play session').click()
    expect(p.locator('#play-status')).to_contain_text('Play session saved')
    expect(p.get_by_role('button',name='We changed something')).to_have_count(0)
    p.get_by_role('button',name='Reinvent for this journey').click()
    expect(p.locator('#detail')).to_contain_text('Log a completed play session first.')
    p.get_by_role('button',name='Played it').click()
    expect(share_play).not_to_be_checked()
    for width in (320, 390, 1200):
        p.set_viewport_size({'width':width,'height':900})
        expect(share_play).to_be_visible()
        assert share_play.evaluate('e => e.getBoundingClientRect().left >= 0 && e.parentElement.getBoundingClientRect().right <= innerWidth')
    share_play.check()
    p.route('**/share-play',lambda route:route.fulfill(status=503, json={'detail':'Try again.'}), times=1)
    p.get_by_role('button',name='Save play session').click()
    expect(p.locator('#play-status')).to_contain_text('Play session saved')
    expect(p.get_by_text('Your play is saved. Sharing the milestone',exact=False)).to_be_visible()
    journal=api.get(base+'/plays').json()
    assert not api.get(base+'/household/journeys').json()[0]['play_shared']
    p.get_by_role('button',name='Retry sharing milestone').click()
    expect(p.get_by_text('The other family can now see that you played.')).to_be_visible()
    assert api.get(base+'/plays').json()==journal
    expect(p.locator('#play-status')).to_contain_text('Ready to reinvent')
    p.get_by_role('button',name='We changed something').click()
    note='Roll with the other hand on the second turn.'
    line=p.locator('.quick-version textarea')
    line.fill('   ')
    p.get_by_role('button',name='Save our version').click()
    expect(p.locator('.quick-version')).to_contain_text('Write one change')
    assert not api.get(base+'/household/drafts').json()
    line.fill(note)
    expect(p.locator('.quick-version [role=status]')).to_be_empty()
    expect(p.locator('#detail')).not_to_contain_text('Log a completed play session first.')
    line.blur()
    for width in (320,390,1200):
        p.set_viewport_size({'width':width,'height':900})
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if folder:=os.getenv('PILOT_REVIEW'):
            p.locator('.quick-version').evaluate("e=>e.scrollIntoView({block:'center'})")
            p.screenshot(path=Path(folder)/f'quick-{width}.png')
    p.get_by_role('button',name='Save our version').click()
    expect(p.locator('.quick-version')).to_contain_text('You made it your own.')
    if folder:=os.getenv('PILOT_REVIEW'):
        p.locator('.quick-version').evaluate("e=>{e.blur();e.scrollIntoView({block:'center'})}")
        p.screenshot(path=Path(folder)/'saved.png')
    draft,=api.get(base+'/household/drafts').json()
    assert draft['parent_id']==root and draft['journey_id'] and not draft['trial']
    assert draft['fields']['steps']==chr(10).join(data['steps'])
    assert draft['fields']['materials']==data['materials'] and draft['fields']['change_note']==note
    assert note not in api.get(base+'/experiences').text()
    p.reload()
    p.get_by_role('button',name='My collection').click()
    expect(p.locator('.route-card')).to_contain_text('Your version is saved')
    expect(p.get_by_role('button',name='Share play milestone')).to_have_count(0)
    expect(p.locator('.route-card')).to_contain_text('Played together')
    p.get_by_role('button',name='Open private drafts').click()
    expect(p.locator('#idea-list')).to_contain_text(note)
    p.get_by_role('button',name='Resume',exact=True).click()
    p.set_viewport_size({'width':390,'height':900})
    p.get_by_label('Rules',exact=True).check()
    p.locator('#idea-name').fill('Switch-Hand Cup Kingdom')
    p.locator('.cover-field summary').click()
    p.get_by_label('Postcard',exact=True).check()
    expect(p.locator('#preview-art')).to_have_attribute('src','/static/art/future-postcard.svg')
    p.locator('#idea-next').click()
    p.locator('#idea-next').click()
    p.locator('textarea[name=steps]').fill('Build a small cup tower.\nRoll twice, switching hands for the second roll.')
    expect(p.locator('textarea[name=change_note]')).to_have_value(note)
    p.locator('#idea-next').click()
    p.locator('#trial-worked').click()
    p.locator('#submission [type=submit]').click()
    expect(p.locator('#submit-status')).to_contain_text('Saved for review')
    assert api.post(base+'/admin/login',data={'password':ADMIN_TEST_PASSWORD}).ok
    item=next(x for x in api.get(base+'/admin/submissions').json() if x['parent_id']==root)
    # The sender must not see a pending title or an extra stop.
    sender=p.context.browser.new_context(viewport={'width':1200,'height':900})
    try:
        sender.add_cookies(original_cookies)
        page=sender.new_page()
        page.goto(account_server+'/')
        early_notice=page.locator('#homecoming-banner')
        expect(early_notice).to_contain_text('Another family played your rule!')
        expect(early_notice).not_to_contain_text(note)
        early_notice.get_by_role('button',name='Open your activity').click()
        expect(page.locator('#detail h1')).to_be_visible()
        with page.expect_response(lambda r:r.url.endswith('/homecomings?unread=true')):
            page.goto(account_server+'/')
        expect(early_notice).to_be_hidden()
        page.get_by_role('button',name='My collection').click()
        waiting=page.locator('.route-card')
        expect(waiting).to_contain_text('With another household')
        expect(waiting).to_contain_text('Invitation accepted')
        expect(waiting).to_contain_text('Played together')
        expect(waiting).not_to_contain_text(note)
        if folder:=os.getenv('PILOT_REVIEW'):
            page.screenshot(path=Path(folder)/'milestones.png')
        expect(waiting).not_to_contain_text('Switch-Hand Cup Kingdom')
        expect(waiting.locator('.route-preview-stop')).to_have_count(1)
        expect(waiting.locator('progress')).to_have_count(0)
        if folder:=os.getenv('JOURNAL_REVIEW'):
            page.screenshot(path=Path(folder)/'waiting.png')
    finally:
        sender.close()
    checks.update(relationship_checked=True,trial_checked=True,source_token=item['origin']['source_token'])
    assert api.post(base+'/admin/submissions/'+item['id']+'/decision',data=checks).ok
    p.get_by_role('button',name='My collection').click()
    journey=p.locator('.route-card')
    expect(journey.locator('.route-preview')).to_contain_text('Switch-Hand Cup Kingdom')
    expect(journey.locator('.route-history')).to_have_attribute('open','')
    expect(journey.locator('.route-stops li')).to_have_count(2)
    expect(journey.locator('.route-preview-stop')).to_have_count(2)
    expect(journey.locator('.journey-moments')).to_contain_text(note)
    expect(journey).not_to_contain_text('Played together')
    expect(journey.locator('.route-milestone')).to_contain_text('3')
    journey.locator('.route-preview').get_by_role('button',name='Switch-Hand Cup Kingdom').click()
    expect(p.locator('nav [data-page=workshop]')).to_have_attribute('aria-current','page')
    history_url='**/api/household/journeys/*/stops?offset=0'
    p.route(history_url,lambda route:route.fulfill(status=503,json={'detail':'Please retry.'}))
    p.get_by_role('button',name='Back to Journeys').click()
    expect(journey.locator('.route-history')).to_contain_text('Please retry.')
    p.unroute(history_url)
    journey.get_by_role('button',name='Retry history').click()
    expect(journey.locator('.route-stops li')).to_have_count(2)
    expect(journey.locator('.route-stops')).to_contain_text('Switch-Hand Cup Kingdom')
    journey.locator('.route-history summary').click()
    p.get_by_role('button',name='Library',exact=True).click()
    expect(p.get_by_role('region',name='Private experience journal')).to_be_visible()
    expect(p.locator('.route-card')).to_have_count(0)
    p.get_by_role('button',name='My ideas',exact=True).focus()
    p.keyboard.press('Enter')
    expect(p.get_by_role('button',name='My ideas',exact=True)).to_have_attribute('aria-pressed','true')
    expect(p.get_by_role('heading',name='Approved submissions')).to_be_visible()
    expect(p.get_by_role('button',name='Open private drafts')).to_be_visible()
    expect(p.get_by_role('region',name='Private experience journal')).to_have_count(0)
    p.get_by_role('button',name='Journeys',exact=True).click()
    expect(p.locator('.route-card')).to_contain_text('Switch-Hand Cup Kingdom')
    for width in (320,1200):
        p.set_viewport_size({'width':width,'height':930})
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if folder:=os.getenv('TRAVEL_REVIEW'):
            p.locator('.journeys').screenshot(path=Path(folder)/f'journey-{width}.png')
    p.get_by_role('button',name='Pass it onward').click()
    assert p.locator('.route-card input').input_value()!=code
    p.get_by_role('button',name='My collection').click()
    expect(p.locator('.route-title strong')).to_have_text('Invitation open')
    expect(p.get_by_role('button',name='Return to the creator')).to_have_count(0)
    p.context.clear_cookies()
    p.context.add_cookies(original_cookies)
    p.goto(account_server+'/')
    notice=p.locator('#homecoming-banner')
    expect(notice).to_contain_text('Your idea inspired someone!')
    expect(notice).to_contain_text('2 households')
    with p.expect_response(lambda r:r.url.endswith('/seen')) as response:
        notice.get_by_role('button',name=re.compile('^See what it became:')).click()
    assert response.value.ok and response.value.request.method=='POST'
    expect(notice).to_be_hidden()
    reveal=p.locator('#homecoming')
    expect(reveal).to_be_visible()
    expect(reveal.locator('h1')).to_be_focused()
    expect(reveal.get_by_role('heading',name='Your rule',exact=True)).to_be_visible()
    expect(reveal.get_by_role('heading',name='Their twist',exact=True)).to_be_visible()
    expect(reveal.locator('.homecoming-story li')).to_have_count(2)
    expect(reveal.locator('.homecoming-compare')).to_contain_text('Switch-Hand Cup Kingdom')
    expect(reveal.locator('.homecoming-changed').first).to_be_visible()
    expect(reveal.locator('.homecoming-full-comparison')).not_to_have_attribute('open','')
    expect(reveal.locator('.homecoming-full-comparison').get_by_text('Safety',exact=True)).to_be_hidden()
    reveal.get_by_text('View full comparison',exact=True).click()
    expect(reveal.locator('.homecoming-full-comparison').get_by_text('Safety',exact=True)).to_be_visible()
    reveal.get_by_role('button',name='Save private keepsake').click()
    expect(reveal.get_by_role('button',name='Remove keepsake')).to_be_visible()
    assert reveal.locator('.homecoming-ending').evaluate('(el)=>Boolean(el.compareDocumentPosition(document.querySelector(".homecoming-compare")) & Node.DOCUMENT_POSITION_PRECEDING)')
    for width in (320,1200):
        p.set_viewport_size({'width':width,'height':930})
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    reveal.get_by_role('button',name='Play the new version').click()
    expect(p.locator('#detail h1')).to_have_text('Switch-Hand Cup Kingdom')
    expect(p.locator('#detail .art').first).to_have_attribute('src','/static/art/future-postcard.svg')
    p.get_by_role('button',name='Back to Homecoming',exact=True).click()
    expect(reveal).to_be_visible()
    reveal.get_by_role('button',name='Play the new version').click()
    p.get_by_role('button',name='Played it').click()
    p.get_by_role('button',name='Save play session').click()
    expect(p.locator('#play-status')).to_contain_text('Play session saved')
    p.get_by_role('button',name='My collection').click()
    p.get_by_role('button',name='Homecomings',exact=True).click()
    p.locator('.homecoming-collection').get_by_role('button',name=re.compile('^See what it became:')).click()
    expect(p.locator('#homecoming')).to_contain_text('You have logged a completed play session')
    expect(p.locator('#homecoming').get_by_role('button',name='Remove keepsake')).to_be_visible()



def test_for_today_respects_total_time_and_exact_count(browser_page):
    p=browser_page
    p.set_viewport_size({'width':320,'height':844})
    p.get_by_role('button',name='Adjust for today').click()
    p.get_by_role('combobox',name='People',exact=True).select_option('5')
    p.get_by_role('combobox',name='Time',exact=True).select_option('15')
    p.locator('#materials-picker summary').click()
    for name in ('cups','soft ball'):
        p.locator('#filter-materials').get_by_label(name,exact=True).check()
    p.keyboard.press('Escape')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    search=p.get_by_role('searchbox',name='Search activities')
    # The seated variation also mentions Cup Kingdom in its invitation.
    search.fill('topple it in one roll')
    p.get_by_role('button',name='Find my experience').click()
    expect(p.locator('#cards .empty')).to_contain_text('5 people')
    expect(p.locator('#cards .empty')).to_contain_text('15 min total')
    p.get_by_role('button',name='Change today’s filters').click()
    expect(p.get_by_role('combobox',name='People',exact=True)).to_be_focused()
    p.get_by_role('combobox',name='Time',exact=True).select_option('30')
    p.get_by_role('button',name='Find my experience').click()
    expect(p.locator('#cards .facts').first).to_contain_text('18 min total')
    expect(p.locator('.pick-name')).to_have_text('Cup Kingdom')


def test_one_line_version_on_editorial_activity(creator,account_server):
    p=creator
    p.goto(account_server+'/?experience=cup-kingdom')
    p.get_by_role('button',name='Played it').click()
    p.get_by_role('button',name='Save play session').click()
    line=p.get_by_label('What rule did your kid change?')
    expect(line).to_have_attribute('maxlength','300')
    line.fill('One hand only.')
    p.get_by_role('button',name='Save our version').click()
    p.get_by_role('button',name='Develop our version').click()
    expect(p.locator('#idea-name')).to_have_value('Cup Kingdom')
    expect(p.locator('#submission [name=change_note]')).to_have_value('One hand only.')
    drafts=p.request.get(account_server+'/api/household/drafts').json()
    assert len(drafts)==1 and drafts[0]['journey_id'] is None
    assert drafts[0]['fields']['safety'] and drafts[0]['fields']['materials']
    assert not p.request.get(account_server+'/api/workshop').json()['pending']


def test_disabled_video_controls(browser_page, live_server):
    page = browser_page
    page.route("**/api/household/session", lambda route: route.fulfill(
        json={"enabled": False, "household": None, "video_uploads_enabled": False}
    ))
    page.goto(live_server + "/?experience=cup-kingdom")
    expect(page.locator(".video-panel")).to_be_hidden()
    expect(page.get_by_role("button", name="Add private video")).to_be_hidden()
    page.get_by_role("button", name="Reinvent this").click()
    expect(page.get_by_label("Experience name")).to_be_visible()
    expect(page.locator("#create-video-file")).to_be_hidden()
    expect(page.locator("#create-video-file")).to_be_disabled()


def test_account_data_download_and_delete(creator):
    import json
    p = creator
    from urllib.parse import urljoin
    p.goto(urljoin(p.url,'/account'))
    p.get_by_role('button',name='Download household data').wait_for()
    with p.expect_download() as download:
        p.get_by_role('button',name='Download household data').click()
    archive=json.loads(Path(download.value.path()).read_text())
    username=archive['household']['username']
    p.get_by_text('Delete household',exact=True).click()
    p.get_by_label('Confirm your household username').fill(username)
    p.get_by_role('button',name='Permanently delete household').click()
    expect(p.get_by_role('button',name='Download household data')).to_be_hidden()
    assert p.request.get(p.url.split('/account')[0]+'/api/household/data').status==401
