# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError


class TestPurchaseApproval(TransactionCase):

    def setUp(self):
        super(TestPurchaseApproval, self).setUp()
        
        # Create test users
        self.user_purchase = self.env['res.users'].create({
            'name': 'Purchase User',
            'login': 'purchase_user',
            'email': 'purchase@test.com',
            'groups_id': [(4, self.env.ref('enkeipur_kizai.group_purchase_approval_user').id)]
        })
        
        self.user_manager = self.env['res.users'].create({
            'name': 'Purchase Manager',
            'login': 'purchase_manager',
            'email': 'manager@test.com',
            'groups_id': [(4, self.env.ref('enkeipur_kizai.group_purchase_approval_manager').id)]
        })
        
        # Create test vendor
        self.vendor = self.env['res.partner'].create({
            'name': 'Test Vendor',
            'is_company': True,
            'supplier_rank': 1,
        })
        
        # Create test product
        self.product = self.env['product.product'].create({
            'name': 'Test Product',
            'type': 'product',
            'list_price': 100.0,
        })

    def test_purchase_order_approval_workflow(self):
        """Test the complete approval workflow"""
        
        # Create purchase order as purchase user
        po = self.env['purchase.order'].with_user(self.user_purchase).create({
            'partner_id': self.vendor.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_qty': 10,
                'price_unit': 100.0,
                'name': self.product.name,
            })]
        })
        
        # Initial state should be draft
        self.assertEqual(po.approval_state, 'draft')
        
        # Send for approval
        po.action_send_for_approval()
        self.assertEqual(po.approval_state, 'pending')
        
        # Check approval record was created
        approval = self.env['purchase.approval'].search([('purchase_order_id', '=', po.id)])
        self.assertTrue(approval)
        self.assertEqual(approval.state, 'pending')
        
        # Approve as manager
        po.with_user(self.user_manager).action_approve()
        self.assertEqual(po.approval_state, 'approved')
        self.assertEqual(po.approver_id, self.user_manager)
        
        # Check approval record was updated
        approval.refresh()
        self.assertEqual(approval.state, 'approved')

    def test_purchase_order_rejection(self):
        """Test purchase order rejection"""
        
        # Create and send PO for approval
        po = self.env['purchase.order'].with_user(self.user_purchase).create({
            'partner_id': self.vendor.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_qty': 10,
                'price_unit': 100.0,
                'name': self.product.name,
            })]
        })
        
        po.action_send_for_approval()
        
        # Reject as manager
        po.with_user(self.user_manager).action_reject()
        self.assertEqual(po.approval_state, 'rejected')
        
        # Test reset to draft
        po.action_reset_to_draft()
        self.assertEqual(po.approval_state, 'draft')

    def test_approval_permissions(self):
        """Test that only managers can approve"""
        
        # Create PO and send for approval
        po = self.env['purchase.order'].with_user(self.user_purchase).create({
            'partner_id': self.vendor.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_qty': 10,
                'price_unit': 100.0,
                'name': self.product.name,
            })]
        })
        
        po.action_send_for_approval()
        
        # Purchase user should not be able to approve
        with self.assertRaises(UserError):
            po.with_user(self.user_purchase).action_approve()
        
        # Manager should be able to approve
        po.with_user(self.user_manager).action_approve()
        self.assertEqual(po.approval_state, 'approved')

    def test_batch_approval(self):
        """Test batch approval functionality"""
        
        # Create multiple POs
        pos = []
        for i in range(3):
            po = self.env['purchase.order'].with_user(self.user_purchase).create({
                'partner_id': self.vendor.id,
                'order_line': [(0, 0, {
                    'product_id': self.product.id,
                    'product_qty': 10,
                    'price_unit': 100.0,
                    'name': self.product.name,
                })]
            })
            po.action_send_for_approval()
            pos.append(po)
        
        # Batch approve
        self.env['purchase.order'].with_user(self.user_manager).action_batch_approve([po.id for po in pos])
        
        # Check all are approved
        for po in pos:
            po.refresh()
            self.assertEqual(po.approval_state, 'approved')

    def test_approval_constraints(self):
        """Test approval workflow constraints"""
        
        po = self.env['purchase.order'].with_user(self.user_purchase).create({
            'partner_id': self.vendor.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_qty': 10,
                'price_unit': 100.0,
                'name': self.product.name,
            })]
        })
        
        # Cannot approve draft PO
        with self.assertRaises(UserError):
            po.with_user(self.user_manager).action_approve()
        
        # Cannot reject draft PO
        with self.assertRaises(UserError):
            po.with_user(self.user_manager).action_reject()
        
        # Send for approval first
        po.action_send_for_approval()
        
        # Now approval should work
        po.with_user(self.user_manager).action_approve()
        self.assertEqual(po.approval_state, 'approved')
        
        # Cannot approve already approved PO
        with self.assertRaises(UserError):
            po.with_user(self.user_manager).action_approve()
