import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from backend.services import market_ai_takeaways as takeaways
from backend.services.news_figures import english_amounts, unsupported_figures
from backend.services.news_ranking import rank_stories


def article(symbol, title, score=5.0, hour=9):
    return {'symbol': symbol, 'title': f'{symbol}: {title}', 'score': score, 'summary': 'x',
            'url': f'https://example.com/{symbol}/{hour}', 'publish_date': f'2026-12-30T{hour:02}:00:00'}


class NewsRankingTests(unittest.TestCase):
    def test_same_event_appears_once(self):
        stories = rank_stories([
            article('PLX', 'Petrolimex nhận xếp hạng tín nhiệm lần đầu ở mức AAA', 9.75, 8),
            article('PLX', 'Petrolimex được xếp hạng tín nhiệm dài hạn mức "AAA", cơ sở nào?', 9.75, 9),
            article('PLX', 'S&I Ratings xếp hạng tín nhiệm Petrolimex mức AAA, triển vọng ổn định', 9.6, 10),
            article('NVL', 'Cổ phiếu giảm mạnh', 0.75, 11),
        ])
        self.assertEqual([(s['symbol'], s['coverage']) for s in stories], [('PLX', 3), ('NVL', 1)])

    def test_wide_coverage_beats_a_lone_award(self):
        stories = rank_stories([
            article('GVR', 'Vào Top 500 doanh nghiệp lớn nhất Đông Nam Á', 9.75, 12),
            article('VNM', 'Bà Mai Kiều Liên từ nhiệm', 5.75, 8),
            article('VNM', 'Bà Mai Kiều Liên từ nhiệm Tổng Giám đốc Vinamilk', 5.75, 9),
            article('VNM', 'Bà Mai Kiều Liên nộp đơn từ nhiệm chức tổng giám đốc', 5.75, 10),
        ])
        self.assertEqual([s['symbol'] for s in stories], ['VNM', 'GVR'])


class NewsFigureTests(unittest.TestCase):
    def test_magnitude_must_match(self):
        source = 'Dùng hơn 20.000 tỷ đồng, chiếm 1/5, quý III/2026, tăng 2,5%'
        for text in ('VND 20 trillion', 'VND 20,000 billion', 'up 2.5%', 'Q3 2026'):
            self.assertEqual(unsupported_figures(text, source, english=True), [], text)
        for text in ('VND 20,000 trillion', 'VND 20 billion', 'up 25%', 'up 20%', '2.5 million'):
            self.assertTrue(unsupported_figures(text, source, english=True), text)
        self.assertEqual(unsupported_figures('hơn 20.000 tỷ đồng', source, english=False), [])

    def test_english_amounts(self):
        self.assertEqual(english_amounts('20.000 tỷ đồng, 306 tỷ đồng và 1,5 nghìn tỷ đồng'), {
            '20.000 tỷ đồng': 'VND 20 trillion', '306 tỷ đồng': 'VND 306 billion',
            '1,5 nghìn tỷ đồng': 'VND 1.5 trillion'})


class NewsSummaryTests(unittest.TestCase):
    def test_internal_id_is_removed_from_text(self):
        for text in ('Profit rose. Source: 911c3f77', 'Profit rose. (911c3f77)', 'Profit rose. [source_id: 911c3f77]'):
            self.assertEqual(takeaways._strip_source_id(text, '911c3f77'), 'Profit rose.')

    def test_rejected_story_is_replaced_not_shown_as_placeholder(self):
        now = datetime(2026, 12, 30, 6, tzinfo=timezone.utc)
        items = [{'source_id': f'{i}' * 16, 'symbol': f'AA{i}', 'title': 'Tin', 'excerpt': 'Lãi 20.000 tỷ đồng'}
                 for i in range(7)]

        def fake(prompt):
            batch = takeaways.json.loads(prompt.split('INPUT_JSON:\n')[1])['recent_news_24h']
            return takeaways.json.dumps({'news': [{
                'source_id': i['source_id'], 'title': 'Profit', 
                'summary': 'VND 20,000 trillion' if i['source_id'] == '1' * 16 else 'VND 20 trillion',
                'summary_vi': '20.000 tỷ đồng'} for i in batch]}), 'test'

        with patch.object(takeaways, 'generate', fake), \
                patch.object(takeaways, '_review_news', return_value={}):
            stories, _ = takeaways._summarize_news({'recent_news_24h': items}, now)
        self.assertEqual([s[2]['source_id'] for s in stories], [c * 16 for c in '02345'])

    def test_review_feedback_reaches_the_retry(self):
        now = datetime(2026, 12, 30, 6, tzinfo=timezone.utc)
        item = {'source_id': 'a' * 16, 'symbol': 'VNM', 'title': 'Xin từ nhiệm', 'excerpt': 'Đề nghị từ nhiệm'}
        prompts = []

        def fake(prompt, groq_models=()):
            prompts.append(prompt)
            if groq_models:
                bad = 'resigned' in prompt.split('INPUT_JSON:\n')[1]
                return takeaways.json.dumps({'reviews': [
                    {'source_id': 'a' * 16, 'ok': not bad, 'issue': 'only requested' if bad else ''}]}), 'reviewer'
            summary = 'CEO asked to resign' if 'only requested' in prompt else 'CEO resigned'
            return takeaways.json.dumps({'news': [{
                'source_id': 'a' * 16, 'title': 'CEO news', 'summary': summary,
                'summary_vi': 'Đề nghị từ nhiệm'}]}), 'writer'

        with patch.object(takeaways, 'generate', fake):
            stories, model = takeaways._summarize_news({'recent_news_24h': [item]}, now)
        self.assertEqual((stories[0][0], model, len(prompts)), ('CEO asked to resign', 'writer', 4))
        self.assertNotIn('previous_issue', stories[0][2])

    def test_unavailable_reviewer_does_not_block_news(self):
        story = ('en', 'vi', {'source_id': 'a' * 16, 'title': 't', 'excerpt': 'e', 'title_en': 'en'})
        with patch.object(takeaways, 'generate', side_effect=RuntimeError('down')):
            self.assertEqual(takeaways._review_news([story]), {})


if __name__ == '__main__':
    unittest.main()
