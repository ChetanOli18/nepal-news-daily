from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from core.daily_market_data import _parse_forex, _parse_gold


class DailyMarketDataTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_forex_parser_uses_latest_nrb_date_and_unit(self):
        today = timezone.localdate().isoformat()
        payload = {
            'status': {'code': 200},
            'data': {
                'payload': [{
                    'date': today,
                    'rates': [{
                        'currency': {'iso3': 'INR', 'name': 'Indian Rupee', 'unit': 100},
                        'buy': '160.00',
                        'sell': '160.15',
                    }],
                }],
            },
        }

        result = _parse_forex(payload)

        self.assertEqual(result['date'], today)
        self.assertEqual(result['currencies'][0]['unit'], 100)
        self.assertEqual(result['currencies'][0]['sell'], '160.15')

    def test_gold_parser_maps_federation_rows(self):
        result = _parse_gold([
            {'rateType': 'छापावाल सुन (१० ग्राम)', 'todayBaseRatePerGram': 233195, 'todayDate': '2026-11-01'},
            {'rateType': 'छापावाल सुन (१ तोला)', 'todayBaseRatePerGram': 272000, 'todayDate': '2026-11-01'},
            {'rateType': 'असली चाँदी दर (१० ग्राम)', 'todayBaseRatePerGram': 3129.5, 'todayDate': '2026-11-01'},
            {'rateType': 'असली चाँदी दर (१ तोला)', 'todayBaseRatePerGram': 3650, 'todayDate': '2026-11-01'},
        ])

        self.assertEqual(len(result['rows']), 2)
        self.assertEqual(result['rows'][0]['per_tola'], '272000')
        self.assertEqual(result['rows'][1]['per_10g'], '3129.5')

    def test_daily_data_endpoint_returns_live_source_data(self):
        today = timezone.localdate().isoformat()
        nrb_payload = {
            'status': {'code': 200},
            'data': {
                'payload': [{
                    'date': today,
                    'rates': [{
                        'currency': {'iso3': 'USD', 'name': 'U.S. Dollar', 'unit': 1},
                        'buy': '150.00',
                        'sell': '151.00',
                    }],
                }],
            },
        }
        gold_payload = [
            {'rateType': 'छापावाल सुन (१० ग्राम)', 'todayBaseRatePerGram': 230000, 'todayDate': '2026-11-01'},
            {'rateType': 'छापावाल सुन (१ तोला)', 'todayBaseRatePerGram': 268000, 'todayDate': '2026-11-01'},
            {'rateType': 'असली चाँदी दर (१० ग्राम)', 'todayBaseRatePerGram': 3000, 'todayDate': '2026-11-01'},
            {'rateType': 'असली चाँदी दर (१ तोला)', 'todayBaseRatePerGram': 3500, 'todayDate': '2026-11-01'},
        ]
        with patch('core.daily_market_data._request_json', side_effect=[nrb_payload, gold_payload]):
            response = self.client.get(reverse('core:daily_market_data'))

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['forex']['available'])
        self.assertTrue(data['gold']['available'])
        self.assertEqual(data['forex']['data']['currencies'][0]['code'], 'USD')
        self.assertEqual(data['gold']['data']['rows'][0]['per_tola'], '268000')


class DateConverterTests(SimpleTestCase):
    databases = {'default'}

    def test_converter_page_renders(self):
        response = self.client.get(reverse('core:date_converter'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'वि.सं. बाट ई.सं. मा')
        self.assertContains(response, 'ई.सं. बाट वि.सं. मा')

    def test_converts_bikram_sambat_to_gregorian(self):
        response = self.client.get(reverse('core:date_converter'), {
            'convert': 'bs_to_ad',
            'bs_year': '2077',
            'bs_month': '5',
            'bs_day': '19',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['result']['iso_date'], '2020-09-04')
        self.assertNotIn('error', response.context)

    def test_converts_gregorian_to_bikram_sambat(self):
        response = self.client.get(reverse('core:date_converter'), {
            'convert': 'ad_to_bs',
            'ad_date': '2020-09-04',
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['result']['target_date'], '२०७७ भदौ १९')
        self.assertNotIn('error', response.context)

    def test_rejects_invalid_calendar_date(self):
        response = self.client.get(reverse('core:date_converter'), {
            'convert': 'bs_to_ad',
            'bs_year': '2083',
            'bs_month': '1',
            'bs_day': '32',
        })

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('result', response.context)
        self.assertIn('error', response.context)
