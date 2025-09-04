# Enkeipur Kizai - Purchase Approval Workflow

## Overview

This module extends Odoo 14 Community Edition's Purchase module with a comprehensive approval workflow system, email notifications, and stock monitoring capabilities.

## Features

### 🔄 Purchase Order Approval Workflow
- **Two-level approval process**: Creator → Manager approval
- **Approval states**: Draft → Pending → Approved/Rejected
- **Batch approval**: Approve multiple purchase orders at once
- **Approval history**: Complete audit trail of all approval actions
- **Reset functionality**: Reset rejected orders back to draft

### 📧 Email Notification System
- **Approval request emails**: Automatic notifications to managers
- **Approval confirmation emails**: Notifications to creators when approved/rejected
- **Batch notification emails**: Summary emails for multiple approvals
- **Dynamic email templates**: Customizable templates for different scenarios
- **Direct links**: Email links that take users directly to the relevant PO

### 📊 Stock Monitoring
- **Min/Max monitoring**: Set minimum and maximum stock levels
- **Automatic alerts**: Email notifications when stock is low or critical
- **Periodic checks**: Scheduled monitoring with configurable frequency
- **Responsible users**: Assign specific users to monitor specific products
- **Dashboard views**: Visual overview of stock status across all products

### 🎛️ Advanced Features
- **Comprehensive filtering**: Filter by approval status, creator, approver, dates
- **Kanban dashboards**: Visual workflow management
- **Batch operations**: Send multiple POs to suppliers at once
- **Multi-company support**: Works with multi-company setups
- **Security groups**: Granular permission control

## Installation

1. Copy the `enkeipur_kizai` folder to your Odoo addons directory
2. Update the apps list in Odoo
3. Install the "Enkeipur Kizai - Purchase Approval Workflow" module
4. Configure user groups and permissions as needed

## Configuration

### User Groups
- **Purchase Approval User**: Can create POs and send for approval
- **Purchase Approval Manager**: Can approve/reject POs
- **Stock Monitoring User**: Can monitor assigned products
- **Stock Monitoring Manager**: Can configure monitoring for all products
- **Email Template Administrator**: Can create/modify email templates

### Email Templates
1. Go to Purchase Approval → Configuration → Email Templates
2. Create or modify templates for different notification types
3. Use available variables to customize content
4. Test templates before activating

### Stock Monitoring Setup
1. Go to Stock Monitoring → Configuration → Setup Monitoring
2. Configure min/max levels for products
3. Assign responsible users
4. Set alert frequencies

## Usage

### Creating and Approving Purchase Orders

1. **Create PO**: Create purchase order as normal
2. **Send for Approval**: Click "Send for Approval" button
3. **Manager Review**: Manager receives email notification
4. **Approve/Reject**: Manager can approve or reject with notes
5. **Notification**: Creator receives approval/rejection notification
6. **Send to Supplier**: Send approved POs to suppliers

### Batch Operations

1. **Select Multiple POs**: Use list view to select multiple records
2. **Batch Approve**: Use "Batch Approve" action from the action menu
3. **Batch Send**: Use "Batch Send to Supplier" for approved POs

### Stock Monitoring

1. **Setup Monitoring**: Configure products to monitor
2. **Automatic Checks**: System runs daily checks
3. **Receive Alerts**: Get email notifications for low stock
4. **Take Action**: Create purchase orders directly from monitoring

## Technical Details

### Models
- `purchase.order` (inherited): Added approval workflow fields
- `purchase.approval`: Approval workflow tracking
- `email.template.dynamic`: Customizable email templates
- `stock.monitoring`: Stock level monitoring

### Scheduled Actions
- Daily stock level monitoring
- Daily approval reminders
- Weekly stock summaries
- Monthly cleanup of old records

### Security
- Record-level security rules
- Field-level access control
- Multi-company data isolation
- Audit trail protection

## Customization

### Adding New Email Templates
1. Create new template type in `email.template.dynamic`
2. Add template selection in relevant models
3. Create default template data
4. Update available variables documentation

### Extending Approval Workflow
1. Add new approval states if needed
2. Modify workflow logic in `purchase_order.py`
3. Update views and security rules accordingly
4. Add new email notifications

### Custom Stock Monitoring Rules
1. Extend `stock_monitoring.py` model
2. Add custom alert conditions
3. Create specialized dashboard views
4. Implement custom notification logic

## Troubleshooting

### Common Issues

**Emails not sending**
- Check email server configuration
- Verify user email addresses
- Check email template syntax
- Review system logs for errors

**Approval buttons not visible**
- Check user group membership
- Verify record rules
- Ensure approval state is correct
- Check field permissions

**Stock monitoring not working**
- Verify cron jobs are active
- Check product configuration
- Ensure monitoring records exist
- Review scheduled action logs

### Support

For technical support or customization requests, please contact the development team.

## License

This module is licensed under LGPL-3.

## Credits

Developed by Enkeipur Kizai Development Team for Odoo 14 Community Edition.
