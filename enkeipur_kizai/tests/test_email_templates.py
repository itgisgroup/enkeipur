# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestEmailTemplates(TransactionCase):

    def setUp(self):
        super(TestEmailTemplates, self).setUp()
        
        # Create test user
        self.user = self.env['res.users'].create({
            'name': 'Template Admin',
            'login': 'template_admin',
            'email': 'admin@test.com',
            'groups_id': [(4, self.env.ref('enkeipur_kizai.group_email_template_admin').id)]
        })

    def test_email_template_creation(self):
        """Test creating dynamic email template"""
        
        template = self.env['email.template.dynamic'].create({
            'name': 'Test Approval Template',
            'template_type': 'approval_request',
            'subject': 'Test Subject ${object.name}',
            'body_html': '<p>Test body for ${object.name}</p>',
            'is_active': True,
        })
        
        self.assertEqual(template.name, 'Test Approval Template')
        self.assertEqual(template.template_type, 'approval_request')
        self.assertTrue(template.is_active)

    def test_default_template_constraint(self):
        """Test that only one default template per type is allowed"""
        
        # Create first default template
        template1 = self.env['email.template.dynamic'].create({
            'name': 'Default Template 1',
            'template_type': 'approval_request',
            'subject': 'Subject 1',
            'body_html': '<p>Body 1</p>',
            'is_default': True,
        })
        
        # Try to create second default template of same type
        with self.assertRaises(ValidationError):
            self.env['email.template.dynamic'].create({
                'name': 'Default Template 2',
                'template_type': 'approval_request',
                'subject': 'Subject 2',
                'body_html': '<p>Body 2</p>',
                'is_default': True,
            })

    def test_set_as_default_action(self):
        """Test setting template as default"""
        
        # Create two templates of same type
        template1 = self.env['email.template.dynamic'].create({
            'name': 'Template 1',
            'template_type': 'approval_request',
            'subject': 'Subject 1',
            'body_html': '<p>Body 1</p>',
            'is_default': True,
        })
        
        template2 = self.env['email.template.dynamic'].create({
            'name': 'Template 2',
            'template_type': 'approval_request',
            'subject': 'Subject 2',
            'body_html': '<p>Body 2</p>',
            'is_default': False,
        })
        
        # Set template2 as default
        template2.action_set_as_default()
        
        # Check that template1 is no longer default
        template1.refresh()
        self.assertFalse(template1.is_default)
        self.assertTrue(template2.is_default)

    def test_get_template_by_type(self):
        """Test getting template by type"""
        
        # Create default template
        template = self.env['email.template.dynamic'].create({
            'name': 'Default Approval Template',
            'template_type': 'approval_request',
            'subject': 'Default Subject',
            'body_html': '<p>Default Body</p>',
            'is_default': True,
            'is_active': True,
        })
        
        # Get template by type
        found_template = self.env['email.template.dynamic'].get_template_by_type('approval_request')
        
        self.assertEqual(found_template, template)

    def test_available_variables_computation(self):
        """Test computation of available variables"""
        
        template = self.env['email.template.dynamic'].create({
            'name': 'Test Template',
            'template_type': 'approval_request',
            'subject': 'Test Subject',
            'body_html': '<p>Test Body</p>',
        })
        
        # Check that available variables are computed
        self.assertTrue(template.available_variables)
        self.assertIn('${object.name}', template.available_variables)
        self.assertIn('${object.partner_id.name}', template.available_variables)

    def test_template_copy(self):
        """Test copying template"""
        
        template = self.env['email.template.dynamic'].create({
            'name': 'Original Template',
            'template_type': 'approval_request',
            'subject': 'Original Subject',
            'body_html': '<p>Original Body</p>',
            'is_default': True,
        })
        
        # Copy template
        copied_template = template.copy()
        
        # Check copy properties
        self.assertEqual(copied_template.name, 'Original Template (Copy)')
        self.assertFalse(copied_template.is_default)  # Should not copy default flag
        self.assertEqual(copied_template.template_type, template.template_type)

    def test_create_default_templates(self):
        """Test creation of default templates"""
        
        # Clear existing templates
        self.env['email.template.dynamic'].search([]).unlink()
        
        # Create default templates
        self.env['email.template.dynamic'].create_default_templates()
        
        # Check that default templates were created
        approval_request_template = self.env['email.template.dynamic'].search([
            ('template_type', '=', 'approval_request'),
            ('is_default', '=', True)
        ])
        
        approval_notification_template = self.env['email.template.dynamic'].search([
            ('template_type', '=', 'approval_notification'),
            ('is_default', '=', True)
        ])
        
        self.assertTrue(approval_request_template)
        self.assertTrue(approval_notification_template)

    def test_template_activation_deactivation(self):
        """Test template activation/deactivation"""
        
        template = self.env['email.template.dynamic'].create({
            'name': 'Test Template',
            'template_type': 'approval_request',
            'subject': 'Test Subject',
            'body_html': '<p>Test Body</p>',
            'is_active': True,
        })
        
        # Deactivate template
        template.is_active = False
        
        # Should not be found when searching for active templates
        active_templates = self.env['email.template.dynamic'].search([
            ('template_type', '=', 'approval_request'),
            ('is_active', '=', True)
        ])
        
        self.assertNotIn(template, active_templates)
