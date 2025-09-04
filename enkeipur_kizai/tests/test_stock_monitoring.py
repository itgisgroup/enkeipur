# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase


class TestStockMonitoring(TransactionCase):

    def setUp(self):
        super(TestStockMonitoring, self).setUp()
        
        # Create test product
        self.product = self.env['product.product'].create({
            'name': 'Test Product for Monitoring',
            'type': 'product',
            'list_price': 50.0,
        })
        
        # Create test user
        self.user = self.env['res.users'].create({
            'name': 'Stock User',
            'login': 'stock_user',
            'email': 'stock@test.com',
            'groups_id': [(4, self.env.ref('enkeipur_kizai.group_stock_monitoring_user').id)]
        })

    def test_stock_monitoring_creation(self):
        """Test creating stock monitoring record"""
        
        monitoring = self.env['stock.monitoring'].create({
            'product_id': self.product.id,
            'min_qty': 10.0,
            'max_qty': 100.0,
            'responsible_user_id': self.user.id,
        })
        
        self.assertEqual(monitoring.product_id, self.product)
        self.assertEqual(monitoring.min_qty, 10.0)
        self.assertEqual(monitoring.max_qty, 100.0)
        self.assertTrue(monitoring.is_active)

    def test_stock_status_computation(self):
        """Test stock status computation"""
        
        monitoring = self.env['stock.monitoring'].create({
            'product_id': self.product.id,
            'min_qty': 10.0,
            'max_qty': 100.0,
            'responsible_user_id': self.user.id,
        })
        
        # Mock current quantity to test different statuses
        # This would require creating actual stock moves in a real test
        
        # Test with zero stock (critical)
        monitoring.current_qty = 0.0
        monitoring._compute_stock_status()
        self.assertEqual(monitoring.stock_status, 'critical')
        
        # Test with low stock
        monitoring.current_qty = 5.0
        monitoring._compute_stock_status()
        self.assertEqual(monitoring.stock_status, 'low')
        
        # Test with normal stock
        monitoring.current_qty = 50.0
        monitoring._compute_stock_status()
        self.assertEqual(monitoring.stock_status, 'ok')
        
        # Test with overstock
        monitoring.current_qty = 150.0
        monitoring._compute_stock_status()
        self.assertEqual(monitoring.stock_status, 'overstock')

    def test_stock_monitoring_check(self):
        """Test manual stock level check"""
        
        monitoring = self.env['stock.monitoring'].create({
            'product_id': self.product.id,
            'min_qty': 10.0,
            'max_qty': 100.0,
            'responsible_user_id': self.user.id,
        })
        
        # Test manual check
        result = monitoring.action_check_stock_level()
        
        # Should return notification action
        self.assertEqual(result['type'], 'ir.actions.client')
        self.assertEqual(result['tag'], 'display_notification')
        
        # Last check date should be updated
        self.assertTrue(monitoring.last_check_date)

    def test_setup_monitoring_for_all_products(self):
        """Test bulk setup of monitoring for all products"""
        
        # Create additional test products
        products = []
        for i in range(3):
            product = self.env['product.product'].create({
                'name': f'Test Product {i}',
                'type': 'product',
                'list_price': 50.0,
            })
            products.append(product)
        
        # Setup monitoring for all products
        result = self.env['stock.monitoring'].setup_monitoring_for_all_products()
        
        # Should return success notification
        self.assertEqual(result['type'], 'ir.actions.client')
        
        # Check that monitoring records were created
        for product in products:
            monitoring = self.env['stock.monitoring'].search([('product_id', '=', product.id)])
            self.assertTrue(monitoring)

    def test_alert_frequency_logic(self):
        """Test alert frequency logic"""
        
        monitoring = self.env['stock.monitoring'].create({
            'product_id': self.product.id,
            'min_qty': 10.0,
            'max_qty': 100.0,
            'responsible_user_id': self.user.id,
            'alert_frequency': 'daily',
        })
        
        # No previous alert - should send
        self.assertTrue(monitoring._should_send_alert())
        
        # Set last alert to now - should not send
        monitoring.last_alert_date = monitoring.last_check_date
        self.assertFalse(monitoring._should_send_alert())

    def test_cron_stock_monitoring(self):
        """Test cron job for stock monitoring"""
        
        # Create monitoring records
        monitoring1 = self.env['stock.monitoring'].create({
            'product_id': self.product.id,
            'min_qty': 10.0,
            'max_qty': 100.0,
            'responsible_user_id': self.user.id,
            'is_active': True,
        })
        
        # Create inactive monitoring (should be skipped)
        monitoring2 = self.env['stock.monitoring'].create({
            'product_id': self.product.id,
            'min_qty': 10.0,
            'max_qty': 100.0,
            'responsible_user_id': self.user.id,
            'is_active': False,
        })
        
        # Run cron job
        self.env['stock.monitoring'].cron_check_stock_levels()
        
        # Active monitoring should have updated check date
        monitoring1.refresh()
        self.assertTrue(monitoring1.last_check_date)
        
        # Inactive monitoring should not be updated
        monitoring2.refresh()
        # This test would need more setup to verify properly
