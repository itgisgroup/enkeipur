# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime, timedelta
import logging

_logger = logging.getLogger(__name__)


class StockMonitoring(models.Model):
    _name = 'stock.monitoring'
    _description = 'Stock Level Monitoring'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'last_check_date desc'
    _rec_name = 'product_id'

    product_id = fields.Many2one(
        'product.product', string='Product',
        required=True, ondelete='cascade',
        domain=[('type', '=', 'product')],
        help="Product to monitor")
    
    location_id = fields.Many2one(
        'stock.location', string='Location',
        domain=[('usage', '=', 'internal')],
        help="Specific location to monitor (leave empty for all locations)")
    
    current_qty = fields.Float(
        string='Current Quantity',
        compute='_compute_current_qty',
        help="Current stock quantity")
    
    min_qty = fields.Float(
        string='Minimum Quantity', required=True,
        help="Minimum stock level threshold")
    
    max_qty = fields.Float(
        string='Maximum Quantity',
        help="Maximum stock level threshold")
    
    responsible_user_id = fields.Many2one(
        'res.users', string='Responsible User',
        tracking=True, help="User to notify when stock levels are critical")
    
    last_check_date = fields.Datetime(
        string='Last Check Date',
        default=fields.Datetime.now,
        help="Last time stock levels were checked")
    
    last_alert_date = fields.Datetime(
        string='Last Alert Date',
        help="Last time an alert was sent")
    
    is_active = fields.Boolean(
        string='Active', default=True,
        help="Whether monitoring is active for this product")
    
    alert_frequency = fields.Selection([
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly')
    ], string='Alert Frequency', default='daily',
       help="How often to send alerts for low stock")
    
    # Status fields
    stock_status = fields.Selection([
        ('ok', 'OK'),
        ('low', 'Low Stock'),
        ('critical', 'Critical'),
        ('overstock', 'Overstock')
    ], string='Stock Status', compute='_compute_stock_status', store=True,
       tracking=True, help="Current stock status")
    
    # Related fields
    product_name = fields.Char(
        related='product_id.name',
        string='Product Name', store=True)
    
    product_code = fields.Char(
        related='product_id.default_code',
        string='Product Code', store=True)
    
    uom_id = fields.Many2one(
        related='product_id.uom_id',
        string='Unit of Measure', store=True)
    
    company_id = fields.Many2one(
        'res.company', string='Company',
        default=lambda self: self.env.company,
        help="Company this monitoring belongs to")

    @api.depends('product_id', 'location_id')
    def _compute_current_qty(self):
        """Compute current stock quantity"""
        for record in self:
            if record.product_id:
                domain = [('product_id', '=', record.product_id.id)]
                if record.location_id:
                    domain.append(('location_id', '=', record.location_id.id))
                
                quants = self.env['stock.quant'].search(domain)
                record.current_qty = sum(quants.mapped('quantity'))
            else:
                record.current_qty = 0.0

    @api.depends('current_qty', 'min_qty', 'max_qty')
    def _compute_stock_status(self):
        """Compute stock status based on current quantity"""
        for record in self:
            if record.current_qty <= 0:
                record.stock_status = 'critical'
            elif record.current_qty <= record.min_qty:
                record.stock_status = 'low'
            elif record.max_qty and record.current_qty >= record.max_qty:
                record.stock_status = 'overstock'
            else:
                record.stock_status = 'ok'

    @api.model
    def create(self, vals):
        """Override create to set default responsible user"""
        if 'responsible_user_id' not in vals or not vals['responsible_user_id']:
            # Set current user as responsible
            vals['responsible_user_id'] = self.env.user.id
        
        return super(StockMonitoring, self).create(vals)

    def action_check_stock_level(self):
        """Manually check stock level for this product"""
        self.ensure_one()
        
        # Recompute current quantity
        self._compute_current_qty()
        self.last_check_date = fields.Datetime.now()
        
        # Check if alert is needed
        if self.stock_status in ['low', 'critical']:
            self.send_stock_alert()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Stock Check Complete'),
                'message': _('Current stock: %.2f %s - Status: %s') % (
                    self.current_qty,
                    self.uom_id.name,
                    dict(self._fields['stock_status'].selection)[self.stock_status]
                ),
                'type': 'info',
                'sticky': False,
            }
        }

    def send_stock_alert(self):
        """Send stock alert email"""
        self.ensure_one()
        
        # Check if we should send alert based on frequency
        if not self._should_send_alert():
            return
        
        # Get email template
        template = self.env['email.template.dynamic'].get_template_by_type('stock_alert')
        if not template:
            _logger.warning('No stock alert email template found')
            return
        
        # Create mail template
        mail_template = self.env['mail.template'].create({
            'name': template.name,
            'model_id': self.env.ref('enkeipur_kizai.model_stock_monitoring').id,
            'subject': template.subject,
            'body_html': template.body_html,
            'email_to': self.responsible_user_id.email,
            'auto_delete': True,
        })
        
        try:
            # Send email with context
            mail_template.with_context(
                product=self.product_id,
                current_qty=self.current_qty,
                min_qty=self.min_qty,
                stock_status=self.stock_status,
                responsible_user=self.responsible_user_id
            ).send_mail(self.id, force_send=True)
            
            # Update last alert date
            self.last_alert_date = fields.Datetime.now()
            
            _logger.info('Stock alert sent for product %s to %s', 
                        self.product_id.name, self.responsible_user_id.name)
        
        except Exception as e:
            _logger.error('Failed to send stock alert for product %s: %s', 
                         self.product_id.name, str(e))
        finally:
            # Clean up temporary template
            mail_template.unlink()

    def _should_send_alert(self):
        """Check if alert should be sent based on frequency"""
        if not self.last_alert_date:
            return True
        
        now = fields.Datetime.now()
        time_diff = now - self.last_alert_date
        
        if self.alert_frequency == 'daily':
            return time_diff >= timedelta(days=1)
        elif self.alert_frequency == 'weekly':
            return time_diff >= timedelta(weeks=1)
        elif self.alert_frequency == 'monthly':
            return time_diff >= timedelta(days=30)
        
        return False

    @api.model
    def cron_check_stock_levels(self):
        """Cron job to check all active stock monitoring records"""
        active_monitors = self.search([('is_active', '=', True)])
        
        low_stock_products = []
        critical_stock_products = []
        
        for monitor in active_monitors:
            # Update stock quantities
            monitor._compute_current_qty()
            monitor.last_check_date = fields.Datetime.now()
            
            # Collect products with issues
            if monitor.stock_status == 'critical':
                critical_stock_products.append(monitor)
            elif monitor.stock_status == 'low':
                low_stock_products.append(monitor)
            
            # Send individual alerts if needed
            if monitor.stock_status in ['low', 'critical'] and monitor._should_send_alert():
                monitor.send_stock_alert()
        
        # Send summary email to managers
        if low_stock_products or critical_stock_products:
            self._send_stock_summary_email(low_stock_products, critical_stock_products)
        
        _logger.info('Stock monitoring cron completed. Checked %d products, %d low stock, %d critical',
                    len(active_monitors), len(low_stock_products), len(critical_stock_products))

    @api.model
    def _send_stock_summary_email(self, low_stock_products, critical_stock_products):
        """Send summary email to purchase managers"""
        # Get purchase managers
        managers = self.env.ref('purchase.group_purchase_manager').users
        
        if not managers:
            return
        
        # Get email template
        template = self.env['email.template.dynamic'].get_template_by_type('stock_alert')
        if not template:
            return
        
        for manager in managers:
            # Create mail template
            mail_template = self.env['mail.template'].create({
                'name': f'Stock Summary - {template.name}',
                'model_id': self.env.ref('res.model_res_users').id,
                'subject': f'Stock Level Summary - {fields.Date.today()}',
                'body_html': self._generate_summary_email_body(low_stock_products, critical_stock_products),
                'email_to': manager.email,
                'auto_delete': True,
            })
            
            try:
                mail_template.send_mail(manager.id, force_send=True)
                _logger.info('Stock summary email sent to %s', manager.name)
            except Exception as e:
                _logger.error('Failed to send stock summary to %s: %s', manager.name, str(e))
            finally:
                mail_template.unlink()

    def _generate_summary_email_body(self, low_stock_products, critical_stock_products):
        """Generate HTML body for summary email"""
        html = '''
        <h2>Stock Level Summary</h2>
        <p>Date: %s</p>
        ''' % fields.Date.today()
        
        if critical_stock_products:
            html += '''
            <h3 style="color: red;">Critical Stock Levels (%d products)</h3>
            <table border="1" style="border-collapse: collapse; width: 100%%;">
                <tr style="background-color: #f2f2f2;">
                    <th>Product</th>
                    <th>Current Qty</th>
                    <th>Min Qty</th>
                    <th>Responsible</th>
                </tr>
            ''' % len(critical_stock_products)
            
            for product in critical_stock_products:
                html += '''
                <tr>
                    <td>%s</td>
                    <td>%.2f %s</td>
                    <td>%.2f %s</td>
                    <td>%s</td>
                </tr>
                ''' % (
                    product.product_name,
                    product.current_qty, product.uom_id.name,
                    product.min_qty, product.uom_id.name,
                    product.responsible_user_id.name
                )
            
            html += '</table><br/>'
        
        if low_stock_products:
            html += '''
            <h3 style="color: orange;">Low Stock Levels (%d products)</h3>
            <table border="1" style="border-collapse: collapse; width: 100%%;">
                <tr style="background-color: #f2f2f2;">
                    <th>Product</th>
                    <th>Current Qty</th>
                    <th>Min Qty</th>
                    <th>Responsible</th>
                </tr>
            ''' % len(low_stock_products)
            
            for product in low_stock_products:
                html += '''
                <tr>
                    <td>%s</td>
                    <td>%.2f %s</td>
                    <td>%.2f %s</td>
                    <td>%s</td>
                </tr>
                ''' % (
                    product.product_name,
                    product.current_qty, product.uom_id.name,
                    product.min_qty, product.uom_id.name,
                    product.responsible_user_id.name
                )
            
            html += '</table><br/>'
        
        html += '''
        <p>Please review and take appropriate action.</p>
        <p>Best regards,<br/>Stock Monitoring System</p>
        '''
        
        return html

    def action_create_purchase_order(self):
        """Create purchase order for this product"""
        self.ensure_one()
        
        if not self.product_id.seller_ids:
            raise UserError(_('No vendors configured for product %s') % self.product_id.name)
        
        # Get default vendor
        vendor = self.product_id.seller_ids[0].name
        
        # Calculate suggested quantity
        suggested_qty = max(self.min_qty * 2, self.max_qty or self.min_qty * 3) - self.current_qty
        
        # Create purchase order
        po_vals = {
            'partner_id': vendor.id,
            'order_line': [(0, 0, {
                'product_id': self.product_id.id,
                'product_qty': suggested_qty,
                'price_unit': self.product_id.seller_ids[0].price or 0.0,
                'name': self.product_id.name,
                'product_uom': self.product_id.uom_po_id.id,
                'date_planned': fields.Datetime.now(),
            })]
        }
        
        po = self.env['purchase.order'].create(po_vals)
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Purchase Order'),
            'res_model': 'purchase.order',
            'res_id': po.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.model
    def setup_monitoring_for_all_products(self):
        """Setup monitoring for all stockable products"""
        products = self.env['product.product'].search([
            ('type', '=', 'product'),
            ('active', '=', True)
        ])
        
        created_count = 0
        for product in products:
            # Check if monitoring already exists
            existing = self.search([('product_id', '=', product.id)])
            if not existing:
                # Create monitoring record with default values
                self.create({
                    'product_id': product.id,
                    'min_qty': product.reordering_min or 10.0,
                    'max_qty': product.reordering_max or 100.0,
                    'responsible_user_id': self.env.user.id,
                })
                created_count += 1
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Monitoring Setup Complete'),
                'message': _('Created monitoring for %d products.') % created_count,
                'type': 'success',
                'sticky': False,
            }
        }
