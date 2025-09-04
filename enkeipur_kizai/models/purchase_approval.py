# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)


class PurchaseApproval(models.Model):
    _name = 'purchase.approval'
    _description = 'Purchase Approval Workflow'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'request_date desc'
    _rec_name = 'purchase_order_id'

    purchase_order_id = fields.Many2one(
        'purchase.order', string='Purchase Order',
        required=True, ondelete='cascade',
        help="Related purchase order")
    
    requester_id = fields.Many2one(
        'res.users', string='Requested By',
        required=True,
        help="User who requested the approval")
    
    approver_id = fields.Many2one(
        'res.users', string='Approver',
        tracking=True, help="User assigned to approve this request")
    
    state = fields.Selection([
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], string='Status', default='pending', required=True,
       tracking=True, help="Current status of the approval request")
    
    request_date = fields.Datetime(
        string='Request Date', required=True,
        default=fields.Datetime.now,
        help="Date when approval was requested")
    
    approval_date = fields.Datetime(
        string='Approval Date',
        help="Date when the request was approved/rejected")
    
    notes = fields.Text(
        string='Notes',
        help="Additional notes from approver")
    
    # Related fields for easy access
    po_name = fields.Char(
        related='purchase_order_id.name',
        string='PO Number', store=True)
    
    po_partner_id = fields.Many2one(
        related='purchase_order_id.partner_id',
        string='Vendor', store=True)
    
    po_amount_total = fields.Monetary(
        related='purchase_order_id.amount_total',
        string='Total Amount', store=True,
        currency_field='po_currency_id')

    po_currency_id = fields.Many2one(
        related='purchase_order_id.currency_id',
        string='Currency', store=True)
    
    company_id = fields.Many2one(
        related='purchase_order_id.company_id',
        string='Company', store=True)

    active = fields.Boolean(
        string='Active', default=True,
        help="Set to false to archive this approval record")

    def action_approve(self):
        """Approve the purchase order"""
        for record in self:
            if record.state != 'pending':
                raise UserError(_('Only pending approvals can be approved.'))
            
            # Check permissions
            if not self.env.user.has_group('purchase.group_purchase_manager'):
                raise UserError(_('You do not have permission to approve purchase orders.'))
            
            # Update approval record
            record.write({
                'state': 'approved',
                'approval_date': fields.Datetime.now(),
                'approver_id': self.env.user.id,
            })
            
            # Update purchase order
            record.purchase_order_id.action_approve()
            
            _logger.info('Purchase approval %s approved by %s', record.id, self.env.user.name)

    def action_reject(self):
        """Reject the purchase order"""
        for record in self:
            if record.state != 'pending':
                raise UserError(_('Only pending approvals can be rejected.'))
            
            # Check permissions
            if not self.env.user.has_group('purchase.group_purchase_manager'):
                raise UserError(_('You do not have permission to reject purchase orders.'))
            
            # Update approval record
            record.write({
                'state': 'rejected',
                'approval_date': fields.Datetime.now(),
                'approver_id': self.env.user.id,
            })
            
            # Update purchase order
            record.purchase_order_id.action_reject()
            
            _logger.info('Purchase approval %s rejected by %s', record.id, self.env.user.name)

    @api.model
    def action_batch_approve(self, approval_ids):
        """Batch approve multiple purchase approvals"""
        approvals = self.browse(approval_ids)
        
        # Validate permissions
        if not self.env.user.has_group('purchase.group_purchase_manager'):
            raise UserError(_('You do not have permission to approve purchase orders.'))
        
        # Validate all approvals can be approved
        for approval in approvals:
            if approval.state != 'pending':
                raise UserError(_('Approval for PO %s is not in pending state.') % approval.po_name)
        
        # Approve all
        po_ids = []
        for approval in approvals:
            approval.write({
                'state': 'approved',
                'approval_date': fields.Datetime.now(),
                'approver_id': self.env.user.id,
            })
            po_ids.append(approval.purchase_order_id.id)
        
        # Batch approve purchase orders
        self.env['purchase.order'].action_batch_approve(po_ids)
        
        _logger.info('Batch approved %d purchase approvals by %s', len(approvals), self.env.user.name)
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('%d Purchase Orders have been approved successfully.') % len(approvals),
                'type': 'success',
                'sticky': False,
            }
        }

    @api.model
    def action_batch_reject(self, approval_ids):
        """Batch reject multiple purchase approvals"""
        approvals = self.browse(approval_ids)
        
        # Validate permissions
        if not self.env.user.has_group('purchase.group_purchase_manager'):
            raise UserError(_('You do not have permission to reject purchase orders.'))
        
        # Validate all approvals can be rejected
        for approval in approvals:
            if approval.state != 'pending':
                raise UserError(_('Approval for PO %s is not in pending state.') % approval.po_name)
        
        # Reject all
        for approval in approvals:
            approval.write({
                'state': 'rejected',
                'approval_date': fields.Datetime.now(),
                'approver_id': self.env.user.id,
            })
            approval.purchase_order_id.action_reject()
        
        _logger.info('Batch rejected %d purchase approvals by %s', len(approvals), self.env.user.name)
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('%d Purchase Orders have been rejected.') % len(approvals),
                'type': 'warning',
                'sticky': False,
            }
        }

    def name_get(self):
        """Custom name_get to display meaningful names"""
        result = []
        for record in self:
            name = _('Approval for %s') % (record.po_name or _('New'))
            result.append((record.id, name))
        return result

    @api.model
    def get_pending_approvals_count(self):
        """Get count of pending approvals for current user"""
        if self.env.user.has_group('purchase.group_purchase_manager'):
            return self.search_count([('state', '=', 'pending')])
        return 0

    @api.model
    def get_my_pending_approvals(self):
        """Get pending approvals assigned to current user"""
        domain = [
            ('state', '=', 'pending'),
            ('approver_id', '=', self.env.user.id)
        ]
        return self.search(domain)

    def action_open_purchase_order(self):
        """Open related purchase order"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Purchase Order'),
            'res_model': 'purchase.order',
            'res_id': self.purchase_order_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def create(self, vals):
        """Override create to set default approver"""
        if 'approver_id' not in vals or not vals['approver_id']:
            # Get default approver from Purchase Manager group
            managers = self.env.ref('purchase.group_purchase_manager').users
            if managers:
                vals['approver_id'] = managers[0].id
        
        return super(PurchaseApproval, self).create(vals)

    def write(self, vals):
        """Override write to track state changes"""
        if 'state' in vals:
            for record in self:
                old_state = record.state
                new_state = vals['state']
                if old_state != new_state:
                    # Log state change in purchase order
                    record.purchase_order_id.message_post(
                        body=_('Approval state changed from %s to %s by %s') % (
                            dict(record._fields['state'].selection)[old_state],
                            dict(record._fields['state'].selection)[new_state],
                            self.env.user.name
                        ),
                        message_type='notification'
                    )
        
        return super(PurchaseApproval, self).write(vals)

    @api.model
    def _cron_send_pending_approval_reminders(self):
        """Cron job to send reminder emails for pending approvals"""
        # Find approvals pending for more than 24 hours
        cutoff_date = fields.Datetime.subtract(fields.Datetime.now(), hours=24)
        pending_approvals = self.search([
            ('state', '=', 'pending'),
            ('request_date', '<=', cutoff_date)
        ])
        
        # Group by approver and send reminder emails
        approvers = pending_approvals.mapped('approver_id')
        for approver in approvers:
            approver_approvals = pending_approvals.filtered(lambda a: a.approver_id == approver)
            template = self.env.ref('enkeipur_kizai.email_template_approval_reminder', raise_if_not_found=False)
            if template:
                try:
                    template.with_context(
                        pending_approvals=approver_approvals,
                        recipient_user=approver
                    ).send_mail(approver.id, force_send=True)
                    _logger.info('Reminder email sent to %s for %d pending approvals', 
                               approver.name, len(approver_approvals))
                except Exception as e:
                    _logger.error('Failed to send reminder email to %s: %s', approver.name, str(e))
