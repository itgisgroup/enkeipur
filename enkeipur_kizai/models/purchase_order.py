# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
import logging

_logger = logging.getLogger(__name__)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    # Override state to add approval states
    state = fields.Selection([
        ('draft', 'RFQ'),
        ('sent', 'RFQ Sent'),
        ('to_approve', 'To Approve'),
        ('purchase', 'Purchase Order'),
        ('done', 'Locked'),
        ('cancel', 'Cancelled')
    ], string='Status', readonly=True, index=True, copy=False, default='draft', tracking=True)

    # Approval workflow fields
    approval_state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('sent_to_supplier', 'Sent to Supplier'),
        ('rejected', 'Rejected')
    ], string='Approval Status', default='draft', tracking=True,
       help="Approval status of the purchase order")

    approver_id = fields.Many2one(
        'res.users', string='Approver',
        help="User who approved this purchase order")
    
    approval_date = fields.Datetime(
        string='Approval Date',
        help="Date when the purchase order was approved")
    
    approval_notes = fields.Text(
        string='Approval Notes',
        help="Notes from the approver")
    
    creator_id = fields.Many2one(
        'res.users', string='Created By',
        default=lambda self: self.env.user,
        readonly=True,
        help="User who created this purchase order")
    
    # Computed fields
    can_approve = fields.Boolean(
        string='Can Approve',
        compute='_compute_can_approve',
        search='_search_can_approve',
        help="Whether current user can approve this PO")

    @api.model
    def create(self, vals):
        """Override create to ensure proper initial values"""
        # Ensure approval_state is draft for new records
        if 'approval_state' not in vals:
            vals['approval_state'] = 'draft'

        # Ensure creator_id is set
        if 'creator_id' not in vals:
            vals['creator_id'] = self.env.user.id

        return super().create(vals)

    def button_confirm(self):
        """Override button_confirm to enforce approval workflow"""
        for record in self:
            # Only allow confirm if approved OR if called from approval workflow OR already confirmed
            if record.approval_state != 'approved' and record.state != 'purchase':
                # Check if this is called from approval workflow
                if not self.env.context.get('from_approval_workflow'):
                    raise UserError(_(
                        'Purchase Order %s must be approved before confirmation. '
                        'Please use "Send for Approval" workflow.'
                    ) % record.name)

        return super().button_confirm()

    def copy(self, default=None):
        """Override copy to reset approval workflow when duplicating PO"""
        if default is None:
            default = {}

        # Reset all approval-related fields to initial state
        default.update({
            'approval_state': 'draft',
            'approver_id': False,
            'approval_date': False,
            'approval_notes': False,
            'creator_id': self.env.user.id,  # Set current user as creator
        })

        # Call parent copy method
        new_po = super().copy(default)

        # Note: approval_history_ids will be automatically excluded from copy
        # since it's a One2many field without copy=True

        _logger.info('PO %s duplicated as %s with clean approval state', self.name, new_po.name)

        return new_po

    def action_rfq_send(self):
        """Override action_rfq_send to update approval state when sending to supplier"""
        result = super().action_rfq_send()

        # If this is an approved PO being sent to supplier, update state
        if self.approval_state == 'approved' and self.state == 'purchase':
            self.approval_state = 'sent_to_supplier'
            self.message_post(
                body=_('Purchase order sent to supplier %s') % self.partner_id.name,
                message_type='notification'
            )

        return result

    approval_history_ids = fields.One2many(
        'purchase.approval', 'purchase_order_id',
        string='Approval History')

    @api.depends('approval_state')
    def _compute_can_approve(self):
        """Compute if current user can approve this PO"""
        for record in self:
            # Check if user is in Purchase Approval Manager group (specific group)
            is_manager = self.env.user.has_group('enkeipur_kizai.group_purchase_approval_manager')
            record.can_approve = (
                record.approval_state == 'pending' and
                is_manager
                # Removed creator check - managers can approve their own POs
            )

    def _search_can_approve(self, operator, value):
        """Search method for can_approve field"""
        if operator == '=' and value:
            # Return domain for records current user can approve
            is_manager = self.env.user.has_group('enkeipur_kizai.group_purchase_approval_manager')
            if is_manager:
                return [
                    ('approval_state', '=', 'pending')
                    # Removed creator check - managers can approve their own POs
                ]
            else:
                return [('id', '=', 0)]  # No records
        elif operator == '=' and not value:
            # Return domain for records current user cannot approve
            return [
                ('approval_state', '!=', 'pending')
            ]
        else:
            return []

    def action_send_for_approval(self):
        """Send purchase order for approval"""
        for record in self:
            if record.approval_state != 'draft':
                raise UserError(_('Only draft purchase orders can be sent for approval.'))

            # Change approval state to pending
            record.approval_state = 'pending'

            # Change PO state to 'to_approve' to show "To Approve" status
            if record.state == 'draft':
                record.state = 'to_approve'

            # Create approval record
            approval_vals = {
                'purchase_order_id': record.id,
                'approver_id': self._get_default_approver().id,
                'state': 'pending',
                'request_date': fields.Datetime.now(),
                'requester_id': self.env.user.id,
            }
            self.env['purchase.approval'].create(approval_vals)

            # Send email notification
            record.send_approval_request_email()

            # Log activity
            record.message_post(
                body=_('Purchase order sent for approval by %s') % self.env.user.name,
                message_type='notification'
            )

        # Return action to reload the current record
        if len(self) == 1:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'purchase.order',
                'res_id': self.id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            # For batch operations, just reload the page
            return {
                'type': 'ir.actions.client',
                'tag': 'reload',
            }

    def action_approve(self):
        """Approve purchase order"""
        for record in self:
            if record.approval_state != 'pending':
                raise UserError(_('Only pending purchase orders can be approved.'))
            
            if not record.can_approve:
                raise UserError(_('You do not have permission to approve this purchase order.'))
            
            # Update approval fields
            record.approver_id = self.env.user.id
            record.approval_date = fields.Datetime.now()
            record.approval_state = 'approved'

            # Auto confirm the purchase order when approved
            if record.state in ['draft', 'sent', 'to_approve']:
                # Directly set state to purchase instead of using button_confirm
                record.state = 'purchase'
                record.date_approve = fields.Datetime.now()

            # Auto send to supplier after confirmation
            if record.state == 'purchase':
                try:
                    record.action_rfq_send()
                    _logger.info('Auto-sent PO %s to supplier after approval', record.name)
                except Exception as e:
                    _logger.error('Failed to auto-send PO %s to supplier: %s', record.name, str(e))

            # Update approval record
            approval = record.approval_history_ids.filtered(lambda a: a.state == 'pending')
            if approval:
                approval[0].write({
                    'state': 'approved',
                    'approval_date': fields.Datetime.now(),
                    'approver_id': self.env.user.id,
                })

            # Send notification email
            record.send_approval_notification()

            # Log activity
            record.message_post(
                body=_('Purchase order approved and sent to supplier by %s') % self.env.user.name,
                message_type='notification'
            )

        # Return action to reload the current record
        if len(self) == 1:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'purchase.order',
                'res_id': self.id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            # For batch operations, just reload the page
            return {
                'type': 'ir.actions.client',
                'tag': 'reload',
            }

    def action_reject(self):
        """Reject purchase order"""
        for record in self:
            if record.approval_state != 'pending':
                raise UserError(_('Only pending purchase orders can be rejected.'))
            
            if not record.can_approve:
                raise UserError(_('You do not have permission to reject this purchase order.'))
            
            # Update approval fields
            record.approval_state = 'rejected'
            record.approver_id = self.env.user.id
            record.approval_date = fields.Datetime.now()
            
            # Update approval record
            approval = record.approval_history_ids.filtered(lambda a: a.state == 'pending')
            if approval:
                approval[0].write({
                    'state': 'rejected',
                    'approval_date': fields.Datetime.now(),
                    'approver_id': self.env.user.id,
                })
            
            # Send notification email
            record.send_rejection_notification()
            
            # Log activity
            record.message_post(
                body=_('Purchase order rejected by %s') % self.env.user.name,
                message_type='notification'
            )

        # Return action to reload the form view to show updated status
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def action_reset_to_draft(self):
        """Reset to draft state"""
        for record in self:
            if record.approval_state not in ['rejected']:
                raise UserError(_('Only rejected purchase orders can be reset to draft.'))
            
            record.approval_state = 'draft'
            record.approver_id = False
            record.approval_date = False
            record.approval_notes = False

        # Return action to reload the form view to show updated status
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def action_batch_send_for_approval(self):
        """Batch send multiple purchase orders for approval"""
        sent_count = 0
        errors = []

        for po in self:
            if po.approval_state == 'draft':
                try:
                    po.action_send_for_approval()
                    sent_count += 1
                except Exception as e:
                    errors.append(f"PO {po.name}: {str(e)}")
                    _logger.error('Failed to send PO %s for approval: %s', po.name, str(e))

        # Prepare result message
        if errors:
            message = _('Đã gửi %d đơn hàng để phê duyệt. Lỗi: %s') % (sent_count, '; '.join(errors))
            msg_type = 'warning'
        else:
            message = _('Đã gửi %d đơn hàng để phê duyệt.') % sent_count
            msg_type = 'success'

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Gửi phê duyệt hàng loạt hoàn tất'),
                'message': message,
                'type': msg_type,
                'sticky': False,
            }
        }

    @api.model
    def action_batch_approve(self, po_ids):
        """Batch approve multiple purchase orders"""
        purchase_orders = self.browse(po_ids)
        
        # Validate all POs can be approved
        for po in purchase_orders:
            if po.approval_state != 'pending':
                raise UserError(_('Purchase Order %s is not in pending state.') % po.name)
            if not po.can_approve:
                raise UserError(_('You cannot approve Purchase Order %s.') % po.name)
        
        # Approve all POs
        for po in purchase_orders:
            po.action_approve()
        
        # Send batch notification
        self.send_batch_approval_notification(purchase_orders)
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('%d Purchase Orders have been approved successfully.') % len(purchase_orders),
                'type': 'success',
                'sticky': False,
            }
        }

    def _get_default_approver(self):
        """Get default approver for this PO"""
        # Get users in Purchase Approval Manager group (more specific and faster)
        managers = self.env.ref('enkeipur_kizai.group_purchase_approval_manager').users
        if managers:
            return managers[0]
        return self.env.user

    def send_approval_request_email(self):
        """Send approval request email to all Purchase Approval Managers"""
        template = self.env.ref('enkeipur_kizai.email_template_approval_request', raise_if_not_found=False)
        if template:
            # Get all Purchase Approval Managers (specific group, faster query)
            managers = self.env.ref('enkeipur_kizai.group_purchase_approval_manager').users

            if managers:
                # Send to all managers at once using comma-separated emails
                manager_emails = [m.email for m in managers if m.email]
                if manager_emails:
                    try:
                        # Send email using template (for actual email delivery)
                        template.with_context(
                            email_to=','.join(manager_emails)
                        ).send_mail(self.id, force_send=False)

                        # Also post in chatter for visibility
                        self.message_post(
                            body=_('Approval request sent to managers: %s') % ', '.join([m.name for m in managers]),
                            message_type='notification'
                        )
                        _logger.info('Approval request email sent to %d managers for PO %s', len(manager_emails), self.name)
                    except Exception as e:
                        _logger.error('Failed to send approval request email for PO %s: %s', self.name, str(e))

    def send_approval_notification(self):
        """Send approval notification email to creator"""
        template = self.env.ref('enkeipur_kizai.email_template_approval_notification', raise_if_not_found=False)
        if template:
            try:
                # Send email using template (for actual email delivery)
                template.send_mail(self.id, force_send=True)

                # Also post in chatter for visibility
                self.message_post(
                    body=_('Approval notification sent to %s') % self.creator_id.name,
                    message_type='notification'
                )
                _logger.info('Approval notification email sent for PO %s', self.name)
            except Exception as e:
                _logger.error('Failed to send approval notification email for PO %s: %s', self.name, str(e))

    def send_rejection_notification(self):
        """Send rejection notification email to creator"""
        template = self.env.ref('enkeipur_kizai.email_template_rejection_notification', raise_if_not_found=False)
        if template:
            try:
                # Send email using template (for actual email delivery)
                template.send_mail(self.id, force_send=True)

                # Also post in chatter for visibility
                self.message_post(
                    body=_('Rejection notification sent to %s') % self.creator_id.name,
                    message_type='notification'
                )
                _logger.info('Rejection notification email sent for PO %s', self.name)
            except Exception as e:
                _logger.error('Failed to send rejection notification email for PO %s: %s', self.name, str(e))

    @api.model
    def send_batch_approval_notification(self, purchase_orders):
        """Send batch approval notification"""
        # Group by creator
        creators = purchase_orders.mapped('creator_id')
        for creator in creators:
            creator_pos = purchase_orders.filtered(lambda po: po.creator_id == creator)
            template = self.env.ref('enkeipur_kizai.email_template_batch_approval', raise_if_not_found=False)
            if template:
                try:
                    # Send email with context
                    template.with_context(
                        purchase_orders=creator_pos,
                        recipient_user=creator
                    ).send_mail(creator.id, force_send=True)
                    _logger.info('Batch approval notification sent to %s for %d POs', creator.name, len(creator_pos))
                except Exception as e:
                    _logger.error('Failed to send batch approval notification to %s: %s', creator.name, str(e))



    def action_batch_send_to_supplier(self):
        """Batch send multiple POs to suppliers (for server action)"""
        sent_count = 0

        for po in self:
            if po.approval_state == 'approved' and po.state == 'purchase':
                try:
                    po.action_rfq_send()
                    sent_count += 1
                except Exception as e:
                    _logger.error('Failed to send PO %s to supplier: %s', po.name, str(e))

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Gửi nhà cung cấp hàng loạt hoàn tất'),
                'message': _('Đã gửi %d đơn hàng cho nhà cung cấp.') % sent_count,
                'type': 'success',
                'sticky': False,
            }
        }

    @api.model
    def action_batch_send_to_supplier_legacy(self, po_ids):
        """Batch send multiple POs to suppliers"""
        purchase_orders = self.browse(po_ids)
        
        # Validate all POs are approved
        for po in purchase_orders:
            if po.approval_state != 'approved':
                raise UserError(_('Purchase Order %s is not approved yet.') % po.name)
        
        # Send all POs
        sent_count = 0
        for po in purchase_orders:
            try:
                po.action_send_to_supplier()
                sent_count += 1
            except Exception as e:
                _logger.error('Failed to send PO %s to supplier: %s', po.name, str(e))
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('%d Purchase Orders have been sent to suppliers.') % sent_count,
                'type': 'success',
                'sticky': False,
            }
        }

    @api.constrains('approval_state')
    def _check_approval_state(self):
        """Validate approval state transitions"""
        for record in self:
            if record.approval_state == 'approved' and not record.approver_id:
                raise ValidationError(_('Approved purchase orders must have an approver.'))

    def write(self, vals):
        """Override write to track approval state changes"""
        if 'approval_state' in vals:
            for record in self:
                old_state = record.approval_state
                new_state = vals['approval_state']
                if old_state != new_state:
                    record.message_post(
                        body=_('Approval state changed from %s to %s') % (
                            dict(record._fields['approval_state'].selection)[old_state],
                            dict(record._fields['approval_state'].selection)[new_state]
                        ),
                        message_type='notification'
                    )
        return super(PurchaseOrder, self).write(vals)
