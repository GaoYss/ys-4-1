from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from .models import Bill, Building, FeeType, Payment, Reminder, Room


def make_number(prefix):
    return f"{prefix}{timezone.now().strftime('%Y%m%d%H%M%S%f')}"


def preview_bills(fee_type_id, period, due_date, room_ids=None):
    fee_type = FeeType.objects.get(pk=fee_type_id, is_active=True)
    rooms = Room.objects.all()
    if room_ids:
        rooms = rooms.filter(id__in=room_ids)

    to_generate = []
    to_skip = []
    abnormal_amount = []
    total_amount = Decimal("0.00")

    for room in rooms.select_related("building"):
        room_info = {
            "room_id": room.id,
            "room_label": f"{room.building.name}-{room.room_no}",
            "owner_name": room.owner_name,
            "area": str(room.area),
            "phone": room.phone,
        }

        if not room.is_active:
            to_skip.append({
                **room_info,
                "skip_reason": "房屋未入住",
            })
            continue

        existing_bill = Bill.objects.filter(
            room=room,
            fee_type=fee_type,
            period=period,
        ).exists()

        if existing_bill:
            to_skip.append({
                **room_info,
                "skip_reason": f"{period} {fee_type.name} 账单已存在",
            })
            continue

        amount = fee_type.calculate_amount(room)
        room_info["amount"] = str(amount)
        room_info["fee_name"] = fee_type.name
        room_info["period"] = period
        room_info["due_date"] = due_date

        warnings = []
        if fee_type.billing_method == FeeType.AREA and room.area <= 0:
            warnings.append("房屋面积为0，按面积计费金额异常")
        if amount <= 0:
            warnings.append("计算金额为0或负数")

        if warnings:
            abnormal_amount.append({
                **room_info,
                "warnings": warnings,
            })
        else:
            to_generate.append(room_info)
            total_amount += amount

    return {
        "to_generate": to_generate,
        "to_skip": to_skip,
        "abnormal_amount": abnormal_amount,
        "summary": {
            "total_rooms": rooms.count(),
            "to_generate_count": len(to_generate),
            "to_skip_count": len(to_skip),
            "abnormal_count": len(abnormal_amount),
            "total_amount": str(total_amount),
        },
    }


@transaction.atomic
def generate_bills(fee_type_id, period, due_date, room_ids=None):
    fee_type = FeeType.objects.get(pk=fee_type_id, is_active=True)
    rooms = Room.objects.all()
    if room_ids:
        rooms = rooms.filter(id__in=room_ids)

    created = []
    skipped = 0
    abnormal = 0
    for room in rooms.select_related("building"):
        if not room.is_active:
            skipped += 1
            continue

        existing_bill = Bill.objects.filter(
            room=room,
            fee_type=fee_type,
            period=period,
        ).exists()
        if existing_bill:
            skipped += 1
            continue

        amount = fee_type.calculate_amount(room)
        is_abnormal = False
        if fee_type.billing_method == FeeType.AREA and room.area <= 0:
            is_abnormal = True
        if amount <= 0:
            is_abnormal = True
        if is_abnormal:
            abnormal += 1
            continue

        bill = Bill.objects.create(
            room=room,
            fee_type=fee_type,
            period=period,
            bill_no=make_number("B"),
            amount=amount,
            due_date=due_date,
            status=Bill.UNPAID,
        )
        created.append(bill)
    return created, skipped, abnormal


@transaction.atomic
def pay_bill(bill, method, payer=""):
    if bill.status == Bill.PAID:
        raise ValueError("该账单已缴费")
    if bill.status == Bill.CANCELLED:
        raise ValueError("作废账单不能缴费")

    payment = Payment.objects.create(
        payment_no=make_number("P"),
        bill=bill,
        amount=bill.amount,
        method=method,
        payer=payer or bill.room.owner_name,
        receipt_no=make_number("R"),
    )
    bill.status = Bill.PAID
    bill.paid_at = payment.paid_at
    bill.save(update_fields=["status", "paid_at"])
    return payment


@transaction.atomic
def create_overdue_reminders(channel=Reminder.SMS):
    today = timezone.localdate()
    overdue = Bill.objects.filter(status__in=[Bill.UNPAID, Bill.OVERDUE], due_date__lt=today).select_related(
        "room", "room__building", "fee_type"
    )
    reminders = []
    for bill in overdue:
        bill.status = Bill.OVERDUE
        bill.save(update_fields=["status"])
        message = (
            f"{bill.room.owner_name}您好，您位于{bill.room.building.name}-{bill.room.room_no}的"
            f"{bill.period}{bill.fee_type.name}欠费{bill.amount}元，请尽快缴纳。"
        )
        reminders.append(
            Reminder.objects.create(
                reminder_no=make_number("D"),
                bill=bill,
                channel=channel,
                message=message,
            )
        )
    return reminders


def dashboard_stats():
    today = timezone.localdate()
    Bill.objects.filter(status=Bill.UNPAID, due_date__lt=today).update(status=Bill.OVERDUE)

    bills = Bill.objects.all()
    paid_total = Payment.objects.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    receivable_total = bills.exclude(status=Bill.CANCELLED).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    unpaid_total = bills.filter(status__in=[Bill.UNPAID, Bill.OVERDUE]).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    status_counts = dict(bills.values_list("status").annotate(total=Count("id")))
    recent_bills = bills.select_related("room", "room__building", "fee_type")[:8]

    return {
        "building_count": Building.objects.count(),
        "room_count": Room.objects.count(),
        "bill_count": bills.count(),
        "paid_total": paid_total,
        "receivable_total": receivable_total,
        "unpaid_total": unpaid_total,
        "overdue_count": bills.filter(status=Bill.OVERDUE).count(),
        "status_counts": {
            "unpaid": status_counts.get(Bill.UNPAID, 0),
            "paid": status_counts.get(Bill.PAID, 0),
            "overdue": status_counts.get(Bill.OVERDUE, 0),
            "cancelled": status_counts.get(Bill.CANCELLED, 0),
        },
        "rooms_with_debt": Room.objects.filter(bills__status__in=[Bill.UNPAID, Bill.OVERDUE]).distinct().count(),
        "recent_bills": recent_bills,
    }
