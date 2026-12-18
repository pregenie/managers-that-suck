"""Public crawler routes; the app uses only a disposable in-memory test database."""
import os
import unittest
import xml.etree.ElementTree as ET
os.environ['DATABASE_URL'] = 'sqlite://'
os.environ['SECRET_SALT'] = 'discovery-test-only'
from app import app

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.host = 'https://managersthatsuck.com'

    def test_alias_and_preview_hosts(self):
        with self.client.get('/method?source=profile', headers={'Host': 'www.managersthatsuck.com'}) as response:
            self.assertEqual(response.status_code, 308)
            self.assertEqual(response.location, 'https://managersthatsuck.com/method?source=profile')
        with self.client.get('/method', headers={'Host': 'preview.up.railway.app'}) as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['X-Robots-Tag'], 'noindex, follow')
        with self.client.get('/sitemap.xml', headers={'Host': 'preview.up.railway.app'}) as response:
            self.assertEqual(response.status_code, 404)
        with self.client.get('/robots.txt', headers={'Host': 'preview.up.railway.app'}) as response:
            self.assertIn('Disallow: /', response.text)

    def test_robots_advertises_the_public_sitemap(self):
        response = self.client.get('/robots.txt', base_url=self.host)
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'text/plain')
        self.assertIn('Sitemap: https://managersthatsuck.com/sitemap.xml', response.text)
        self.assertIn('Allow: /', response.text)
        with self.client.head('/robots.txt', base_url=self.host) as head:
            self.assertEqual(head.status_code, 200)

    def test_sitemap_contains_real_canonical_pages_only(self):
        response = self.client.get('/sitemap.xml', base_url=self.host)
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'application/xml')
        root = ET.fromstring(response.data)
        urls = [x.text for x in root.findall('{*}url/{*}loc')]
        self.assertEqual(urls, [self.host + path for path in
                                ('/', '/method', '/rate-a-manager', '/self-assessment')])
        with self.client.head('/sitemap.xml', base_url=self.host) as head:
            self.assertEqual(head.status_code, 200)

    def test_assessment_guides_have_direct_links_and_correct_actions(self):
        with self.client.get('/', base_url=self.host) as home:
            self.assertIn('Search manager reviews', home.text.split('<template')[0])
            for path, action in [('/rate-a-manager', '/#/assess'),
                                 ('/self-assessment', '/#/assess?self=1')]:
                self.assertIn(f'href="{path}"', home.text.split('<template')[0])
                with self.client.get(path, base_url=self.host) as guide:
                    self.assertEqual(guide.status_code, 200)
                    self.assertEqual(guide.text.count('<h1>'), 1)
                    self.assertIn(f'href="{action}"', guide.text)
                    self.assertIn(f'rel="canonical" href="{self.host}{path}"', guide.text)
                    self.assertNotIn('noindex', guide.headers.get('X-Robots-Tag', ''))

    def test_manager_feedback_examples_precede_review_choices(self):
        with self.client.get('/rate-a-manager', base_url=self.host) as guide:
            page = guide.text
            self.assertEqual(page.count('Manager Feedback Questions and Examples | Managers That Suck'), 3)
            prompts = page.split('<ul class="feedback-prompts">', 1)[1].split('</ul>', 1)[0]
            self.assertEqual(prompts.count('<li>'), 3)
            self.assertLess(page.index('Three manager feedback questions'), page.index('Choose a review'))
            self.assertIn('href="/method">Read how MTS-360 scores', page)
            self.assertIn('Check the profile before you submit', page)

    def test_public_guide_navigation(self):
        with self.client.get('/', base_url=self.host) as home:
            menu = home.text.split('aria-label="Assessment guides">', 1)[1].split('</nav>', 1)[0]
            for path, label in [('rate-a-manager', 'Rate a Manager'),
                                ('self-assessment', 'Self-Assessment'),
                                ('method', 'MTS-360 Method')]:
                self.assertIn(f'<a href="/{path}">{label}</a>', menu)
            self.assertIn('property="og:site_name" content="Managers That Suck"', home.text)
        with self.client.get('/method', base_url=self.host) as guide:
            self.assertIn('<h1>The MTS-360 Method for Manager Feedback</h1>', guide.text)
            self.assertIn('href="/rate-a-manager"', guide.text)
            self.assertIn('href="/self-assessment"', guide.text)

    def test_public_verification(self):
        key = '2b5ce27b085dd60de0a28b56d1748385'
        with self.client.get('/' + key + '.txt', base_url=self.host) as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.text.strip(), key)

    def test_method_is_a_readable_canonical_page(self):
        with self.client.get('/method', base_url=self.host) as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn('https://managersthatsuck.com/method', response.text)
            self.assertIn('110 behavior questions', response.text)
            self.assertIn('salted hash', response.text)
            self.assertIn('2026-10-30', response.text)
            self.assertIn('https://crossformdev.com/about.html#philip-regenie', response.text)
            self.assertEqual(response.text.count('<h1>'), 1)

    def test_existing_homepage_and_missing_paths_are_unchanged(self):
        response = self.client.get('/', base_url=self.host)
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)
        self.assertIn('https://crossformdev.com/about.html', response.text)
        self.assertIn('rel="canonical" href="https://managersthatsuck.com/"', response.text)
        self.assertEqual(self.client.get('/missing-discovery-file.xml', base_url=self.host).status_code, 404)

if __name__ == '__main__':
    unittest.main()
