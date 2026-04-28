from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.equipment import equipment
from app.models import Equipment, EquipmentBorrow, Booking
from app import db
from datetime import datetime, date

@equipment.route('/')
@login_required
def list():
    # 获取所有设备
    all_equipments = Equipment.query.order_by(Equipment.id.asc()).all()
    
    # 获取统计信息
    available_count = Equipment.query.filter_by(status='available').count()
    in_use_count = Equipment.query.filter_by(status='in_use').count()
    maintenance_count = Equipment.query.filter_by(status='maintenance').count()
    damaged_count = Equipment.query.filter_by(status='damaged').count()
    
    return render_template('equipment/list.html',
                         equipments=all_equipments,
                         available_count=available_count,
                         in_use_count=in_use_count,
                         maintenance_count=maintenance_count,
                         damaged_count=damaged_count)

@equipment.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限添加设备', 'danger')
        return redirect(url_for('equipment.list'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        type = request.form.get('type')
        description = request.form.get('description')
        status = request.form.get('status', 'available')
        purchase_date = request.form.get('purchase_date')
        last_maintenance = request.form.get('last_maintenance')
        next_maintenance = request.form.get('next_maintenance')
        
        if not name:
            flash('设备名称不能为空', 'danger')
            return redirect(url_for('equipment.add'))
        
        equipment = Equipment(
            name=name,
            type=type,
            description=description,
            status=status,
            purchase_date=datetime.strptime(purchase_date, '%Y-%m-%d').date() if purchase_date else None,
            last_maintenance=datetime.strptime(last_maintenance, '%Y-%m-%d').date() if last_maintenance else None,
            next_maintenance=datetime.strptime(next_maintenance, '%Y-%m-%d').date() if next_maintenance else None
        )
        
        db.session.add(equipment)
        db.session.commit()
        
        flash('设备添加成功！', 'success')
        return redirect(url_for('equipment.list'))
    
    return render_template('equipment/add.html')

@equipment.route('/edit/<int:equipment_id>', methods=['GET', 'POST'])
@login_required
def edit(equipment_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限编辑设备', 'danger')
        return redirect(url_for('equipment.list'))
    
    equipment_obj = Equipment.query.get_or_404(equipment_id)
    
    if request.method == 'POST':
        equipment_obj.name = request.form.get('name')
        equipment_obj.type = request.form.get('type')
        equipment_obj.description = request.form.get('description')
        equipment_obj.status = request.form.get('status', 'available')
        
        purchase_date = request.form.get('purchase_date')
        last_maintenance = request.form.get('last_maintenance')
        next_maintenance = request.form.get('next_maintenance')
        
        equipment_obj.purchase_date = datetime.strptime(purchase_date, '%Y-%m-%d').date() if purchase_date else None
        equipment_obj.last_maintenance = datetime.strptime(last_maintenance, '%Y-%m-%d').date() if last_maintenance else None
        equipment_obj.next_maintenance = datetime.strptime(next_maintenance, '%Y-%m-%d').date() if next_maintenance else None
        
        db.session.commit()
        flash('设备更新成功！', 'success')
        return redirect(url_for('equipment.list'))
    
    return render_template('equipment/edit.html', equipment=equipment_obj)

@equipment.route('/delete/<int:equipment_id>', methods=['POST'])
@login_required
def delete(equipment_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限删除设备', 'danger')
        return redirect(url_for('equipment.list'))
    
    equipment_obj = Equipment.query.get_or_404(equipment_id)
    
    # 检查是否有正在使用的借用记录
    active_borrows = EquipmentBorrow.query.filter_by(
        equipment_id=equipment_id,
        status='borrowed'
    ).count()
    
    if active_borrows > 0:
        flash('该设备有未归还的借用记录，无法删除', 'danger')
        return redirect(url_for('equipment.list'))
    
    # 删除关联的借用记录
    EquipmentBorrow.query.filter_by(equipment_id=equipment_id).delete()
    
    db.session.delete(equipment_obj)
    db.session.commit()
    
    flash('设备删除成功！', 'success')
    return redirect(url_for('equipment.list'))

@equipment.route('/<int:equipment_id>')
@login_required
def detail(equipment_id):
    equipment_obj = Equipment.query.get_or_404(equipment_id)
    
    # 获取借用历史
    borrow_history = EquipmentBorrow.query.filter_by(
        equipment_id=equipment_id
    ).order_by(EquipmentBorrow.borrow_time.desc()).all()
    
    return render_template('equipment/detail.html',
                         equipment=equipment_obj,
                         borrow_history=borrow_history)

@equipment.route('/borrows')
@login_required
def borrows():
    now = datetime.now()
    # 获取所有借用记录
    if current_user.role in ['admin', 'manager']:
        all_borrows = EquipmentBorrow.query.order_by(EquipmentBorrow.borrow_time.desc()).all()
    else:
        all_borrows = EquipmentBorrow.query.filter_by(
            user_id=current_user.id
        ).order_by(EquipmentBorrow.borrow_time.desc()).all()
    
    return render_template('equipment/borrows.html', borrows=all_borrows, now=now)

@equipment.route('/borrow/<int:borrow_id>/return', methods=['POST'])
@login_required
def return_equipment(borrow_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限操作设备归还', 'danger')
        return redirect(url_for('equipment.borrows'))
    
    borrow = EquipmentBorrow.query.get_or_404(borrow_id)
    
    if borrow.status != 'borrowed':
        flash('该设备不是借用状态', 'danger')
        return redirect(url_for('equipment.borrows'))
    
    # 更新借用记录
    borrow.status = 'returned'
    borrow.actual_return_time = datetime.now()
    
    # 更新设备状态
    equipment = Equipment.query.get(borrow.equipment_id)
    equipment.status = 'available'
    
    db.session.commit()
    
    flash('设备归还成功！', 'success')
    return redirect(url_for('equipment.borrows'))

@equipment.route('/maintenance/<int:equipment_id>', methods=['POST'])
@login_required
def maintenance(equipment_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限执行维护操作', 'danger')
        return redirect(url_for('equipment.list'))
    
    equipment_obj = Equipment.query.get_or_404(equipment_id)
    
    # 检查是否有正在使用的借用记录
    active_borrows = EquipmentBorrow.query.filter_by(
        equipment_id=equipment_id,
        status='borrowed'
    ).count()
    
    if active_borrows > 0:
        flash('该设备正在使用中，无法设置为维护状态', 'danger')
        return redirect(url_for('equipment.detail', equipment_id=equipment_id))
    
    equipment_obj.status = 'maintenance'
    equipment_obj.last_maintenance = date.today()
    
    db.session.commit()
    
    flash('设备已设置为维护状态', 'success')
    return redirect(url_for('equipment.detail', equipment_id=equipment_id))

@equipment.route('/repair/<int:equipment_id>', methods=['POST'])
@login_required
def repair(equipment_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限执行维修操作', 'danger')
        return redirect(url_for('equipment.list'))
    
    equipment_obj = Equipment.query.get_or_404(equipment_id)
    
    equipment_obj.status = 'available'
    
    db.session.commit()
    
    flash('设备维修完成，已恢复可用状态', 'success')
    return redirect(url_for('equipment.detail', equipment_id=equipment_id))
