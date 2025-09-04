# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)


class EmailTemplateDynamic(models.Model):
    _name = 'email.template.dynamic'
    _description = 'Dynamic Email Templates for Purchase Workflow'
    _order = 'template_type, name'

    name = fields.Char(
        string='Template Name', required=True,
        help="Name of the email template")
    
    template_type = fields.Selection([
        ('approval_request', 'Approval Request'),
        ('approval_notification', 'Approval Notification'),
        ('rejection_notification', 'Rejection Notification'),
        ('supplier_notification', 'Supplier Notification'),
        ('batch_approval', 'Batch Approval'),
        ('approval_reminder', 'Approval Reminder'),
        ('stock_alert', 'Stock Alert')
    ], string='Template Type', required=True,
       help="Type of email template")
    
    subject = fields.Char(
        string='Email Subject', required=True,
        help="Subject line for the email")
    
    body_html = fields.Html(
        string='Email Body', required=True,
        help="HTML content of the email")
    
    is_active = fields.Boolean(
        string='Active', default=True,
        help="Whether this template is active and can be used")
    
    is_default = fields.Boolean(
        string='Default Template',
        help="Whether this is the default template for this type")
    
    description = fields.Text(
        string='Description',
        help="Description of when to use this template")
    
    # Available variables help text
    available_variables = fields.Text(
        string='Available Variables',
        compute='_compute_available_variables',
        help="List of available variables for this template type")
    
    company_id = fields.Many2one(
        'res.company', string='Company',
        default=lambda self: self.env.company,
        help="Company this template belongs to")

    @api.depends('template_type')
    def _compute_available_variables(self):
        """Compute available variables based on template type"""
        variables_map = {
            'approval_request': """
Available Variables:
- ${object.name} - Purchase Order Number
- ${object.partner_id.name} - Vendor Name
- ${object.amount_total} - Total Amount
- ${object.currency_id.name} - Currency
- ${object.creator_id.name} - Creator Name
- ${object.date_order} - Order Date
- ${ctx.get('approval_url', '')} - Direct link to PO
- ${user.name} - Current User Name
- ${user.email} - Current User Email
            """,
            'approval_notification': """
Available Variables:
- ${object.name} - Purchase Order Number
- ${object.partner_id.name} - Vendor Name
- ${object.amount_total} - Total Amount
- ${object.approver_id.name} - Approver Name
- ${object.approval_date} - Approval Date
- ${object.approval_notes} - Approval Notes
- ${ctx.get('po_url', '')} - Direct link to PO
            """,
            'rejection_notification': """
Available Variables:
- ${object.name} - Purchase Order Number
- ${object.partner_id.name} - Vendor Name
- ${object.approver_id.name} - Approver Name
- ${object.approval_date} - Rejection Date
- ${object.approval_notes} - Rejection Notes
- ${ctx.get('po_url', '')} - Direct link to PO
            """,
            'supplier_notification': """
Available Variables:
- ${object.name} - Purchase Order Number
- ${object.partner_id.name} - Vendor Name
- ${object.amount_total} - Total Amount
- ${object.date_order} - Order Date
- ${object.notes} - Order Notes
- ${object.company_id.name} - Company Name
- ${object.user_id.name} - Responsible User
            """,
            'batch_approval': """
Available Variables:
- ${ctx.get('purchase_orders', [])} - List of Purchase Orders
- ${ctx.get('recipient_user').name} - Recipient Name
- ${user.name} - Approver Name
- ${ctx.get('approval_date', '')} - Approval Date
            """,
            'approval_reminder': """
Available Variables:
- ${ctx.get('pending_approvals', [])} - List of Pending Approvals
- ${ctx.get('recipient_user').name} - Recipient Name
- ${user.name} - Current User Name
            """,
            'stock_alert': """
Available Variables:
- ${ctx.get('products_low_stock', [])} - Products with low stock
- ${ctx.get('recipient_user').name} - Recipient Name
- ${user.name} - Current User Name
- ${ctx.get('check_date', '')} - Check Date
            """
        }
        
        for record in self:
            record.available_variables = variables_map.get(record.template_type, 
                "No specific variables defined for this template type.")

    @api.constrains('is_default', 'template_type')
    def _check_default_template(self):
        """Ensure only one default template per type"""
        for record in self:
            if record.is_default:
                existing_default = self.search([
                    ('template_type', '=', record.template_type),
                    ('is_default', '=', True),
                    ('id', '!=', record.id),
                    ('company_id', '=', record.company_id.id)
                ])
                if existing_default:
                    raise ValidationError(_(
                        'There can only be one default template per type. '
                        'Template "%s" is already set as default for %s.'
                    ) % (existing_default[0].name, record.template_type))

    def action_set_as_default(self):
        """Set this template as default for its type"""
        self.ensure_one()
        
        # Remove default flag from other templates of same type
        other_defaults = self.search([
            ('template_type', '=', self.template_type),
            ('is_default', '=', True),
            ('id', '!=', self.id),
            ('company_id', '=', self.company_id.id)
        ])
        other_defaults.write({'is_default': False})
        
        # Set this as default
        self.is_default = True
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Template "%s" is now the default for %s.') % (
                    self.name, dict(self._fields['template_type'].selection)[self.template_type]
                ),
                'type': 'success',
                'sticky': False,
            }
        }

    def action_preview_template(self):
        """Preview the email template"""
        self.ensure_one()
        
        # Get a sample record based on template type
        sample_record = self._get_sample_record()
        if not sample_record:
            raise ValidationError(_('No sample data available for preview.'))
        
        # Create a temporary mail template
        mail_template = self.env['mail.template'].create({
            'name': f'Preview - {self.name}',
            'model_id': self.env['ir.model'].search([('model', '=', sample_record._name)], limit=1).id,
            'subject': self.subject,
            'body_html': self.body_html,
            'auto_delete': True,
        })
        
        # Generate preview
        try:
            preview_data = mail_template.generate_email(sample_record.id)
            return {
                'type': 'ir.actions.act_window',
                'name': _('Email Preview'),
                'res_model': 'mail.template.preview',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_subject': preview_data.get('subject', ''),
                    'default_body_html': preview_data.get('body_html', ''),
                    'default_template_name': self.name,
                }
            }
        finally:
            # Clean up temporary template
            mail_template.unlink()

    def _get_sample_record(self):
        """Get a sample record for preview based on template type"""
        if self.template_type in ['approval_request', 'approval_notification', 
                                  'rejection_notification', 'supplier_notification']:
            # Get a sample purchase order
            return self.env['purchase.order'].search([], limit=1)
        elif self.template_type == 'batch_approval':
            # Get sample purchase orders
            return self.env['purchase.order'].search([], limit=3)
        elif self.template_type == 'approval_reminder':
            # Get sample approval records
            return self.env['purchase.approval'].search([], limit=1)
        elif self.template_type == 'stock_alert':
            # Get sample product
            return self.env['product.product'].search([('type', '=', 'product')], limit=1)
        
        return False

    def action_test_send(self):
        """Send a test email"""
        self.ensure_one()
        
        if not self.env.user.email:
            raise ValidationError(_('Your user account must have an email address to send test emails.'))
        
        sample_record = self._get_sample_record()
        if not sample_record:
            raise ValidationError(_('No sample data available for testing.'))
        
        # Create temporary mail template
        mail_template = self.env['mail.template'].create({
            'name': f'Test - {self.name}',
            'model_id': self.env['ir.model'].search([('model', '=', sample_record._name)], limit=1).id,
            'subject': f'[TEST] {self.subject}',
            'body_html': self.body_html,
            'email_to': self.env.user.email,
            'auto_delete': True,
        })
        
        try:
            # Send test email
            mail_template.send_mail(sample_record.id, force_send=True)
            _logger.info('Test email sent for template %s to %s', self.name, self.env.user.email)
            
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Test Email Sent'),
                    'message': _('A test email has been sent to %s') % self.env.user.email,
                    'type': 'success',
                    'sticky': False,
                }
            }
        except Exception as e:
            _logger.error('Failed to send test email for template %s: %s', self.name, str(e))
            raise ValidationError(_('Failed to send test email: %s') % str(e))
        finally:
            # Clean up temporary template
            mail_template.unlink()

    @api.model
    def get_template_by_type(self, template_type, company_id=None):
        """Get the default template for a specific type"""
        if not company_id:
            company_id = self.env.company.id
        
        # First try to get default template
        template = self.search([
            ('template_type', '=', template_type),
            ('is_default', '=', True),
            ('is_active', '=', True),
            ('company_id', '=', company_id)
        ], limit=1)
        
        # If no default, get any active template of this type
        if not template:
            template = self.search([
                ('template_type', '=', template_type),
                ('is_active', '=', True),
                ('company_id', '=', company_id)
            ], limit=1)
        
        return template

    def copy(self, default=None):
        """Override copy to handle default flag"""
        if default is None:
            default = {}
        
        # Don't copy the default flag
        default['is_default'] = False
        default['name'] = _('%s (Copy)') % self.name
        
        return super(EmailTemplateDynamic, self).copy(default)

    @api.model
    def create_default_templates(self):
        """Create default email templates if they don't exist"""
        default_templates = [
            {
                'name': 'Default Approval Request',
                'template_type': 'approval_request',
                'subject': 'Purchase Order ${object.name} - Approval Required',
                'body_html': '''
                <p>Dear Manager,</p>
                <p>A new purchase order requires your approval:</p>
                <ul>
                    <li><strong>PO Number:</strong> ${object.name}</li>
                    <li><strong>Vendor:</strong> ${object.partner_id.name}</li>
                    <li><strong>Total Amount:</strong> ${object.amount_total} ${object.currency_id.name}</li>
                    <li><strong>Created by:</strong> ${object.creator_id.name}</li>
                    <li><strong>Order Date:</strong> ${object.date_order}</li>
                </ul>
                <p><a href="${ctx.get('approval_url', '')}" style="background-color: #007cba; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Review & Approve</a></p>
                <p>Best regards,<br/>Purchase Management System</p>
                ''',
                'is_default': True,
                'is_active': True,
            },
            {
                'name': 'Default Approval Notification',
                'template_type': 'approval_notification',
                'subject': 'Purchase Order ${object.name} - Approved',
                'body_html': '''
                <p>Dear ${object.creator_id.name},</p>
                <p>Your purchase order has been approved:</p>
                <ul>
                    <li><strong>PO Number:</strong> ${object.name}</li>
                    <li><strong>Vendor:</strong> ${object.partner_id.name}</li>
                    <li><strong>Total Amount:</strong> ${object.amount_total} ${object.currency_id.name}</li>
                    <li><strong>Approved by:</strong> ${object.approver_id.name}</li>
                    <li><strong>Approval Date:</strong> ${object.approval_date}</li>
                </ul>
                % if object.approval_notes:
                <p><strong>Approval Notes:</strong> ${object.approval_notes}</p>
                % endif
                <p><a href="${ctx.get('po_url', '')}" style="background-color: #28a745; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">View Purchase Order</a></p>
                <p>You can now proceed to send this order to the supplier.</p>
                <p>Best regards,<br/>Purchase Management System</p>
                ''',
                'is_default': True,
                'is_active': True,
            }
        ]
        
        for template_data in default_templates:
            existing = self.search([
                ('template_type', '=', template_data['template_type']),
                ('is_default', '=', True),
                ('company_id', '=', self.env.company.id)
            ])
            if not existing:
                self.create(template_data)
                _logger.info('Created default template for %s', template_data['template_type'])
