from django.utils import timezone
from .models import Notification
from user.models import User
from football_club.firebase_config import send_push_notification
from training.models import PlayerSessionRegistration

def send_notification(title, message, module, recipients, actor=None):
   
    if actor:
        recipients = recipients.exclude(id=actor.id)
       
    notif = Notification.objects.create(
        title=title, message=message, module=module, actor=actor
    )
    notif.recipients.add(*recipients)

    for user in recipients:
        if user.fcm_token:
            try:
                send_push_notification(user.fcm_token, title, message, {"module": module})
            except Exception as e:
                print(f"FCM error for {user.email}: {e}")
    return notif


# --- Role-based event helpers ---

def notify_new_user(user, added_by):
    admins = User.objects.filter(role="admin")
    send_notification(
        title="New User Added",
        message=f"{user.full_name} ({user.role}) was added by {added_by.full_name}",
        module="user",
        recipients=admins,
        actor=added_by
    )

def notify_user_updated(user, updated_by, field_names=None):
    from django.utils.timezone import now
    field_labels = {
        "full_name": "Full name",
        "date_of_birth": "Date of birth",
        "mobile_number": "Mobile number",
        "gender": "Gender",
        "team": "Team",
        "email": "Email",
        "role": "Role",
        "profile_photo": "Profile photo",
    }

    # Convert field names to readable format
    readable_fields = [field_labels.get(field, field.replace("_", " ").title()) for field in field_names or []]
    fields_str = ", ".join(readable_fields) if readable_fields else "details"
    admins = User.objects.filter(role="admin")
    send_notification(
        title=f"User {fields_str} Updated",
        message=f"{user.full_name} ({user.role}) updated by {updated_by.full_name}",
        module="user",
        recipients=admins,
        actor=updated_by,
    )
def notify_new_apparel(apparel, added_by):
    admins = User.objects.filter(role="admin")
    logistics = User.objects.filter(role="logistics")
    recipients = admins | logistics
    send_notification(
        title="New Apparel Added",
        message=f"Apparel '{apparel.name}' ({apparel.total_quantity}) was added by {added_by.full_name}",
        module="apparel",
        recipients=recipients,
        actor=added_by,
    )

def notify_apparel_updated(apparel, updated_by, field_names=None):
    admins = User.objects.filter(role="admin")
    logistics = User.objects.filter(role="logistics")
    fields_str = ", ".join(field_names) if field_names else "details"
    recipients = admins | logistics
    send_notification(
        title=f"Apparel {fields_str} Edited",
        message=f"Apparel '{apparel.name}' {fields_str} updated by {updated_by.full_name}",
        module="apparel",
        recipients=recipients,
        actor=updated_by,
    )

def notify_apparel_deleted(apparel_name, deleted_by):
    admins = User.objects.filter(role="admin")
    logistics = User.objects.filter(role="logistics")
    recipients = admins | logistics
    send_notification(
        title="Apparel Deleted",
        message=f"Apparel '{apparel_name}' deleted by {deleted_by.full_name}",
        module="apparel",
        recipients=recipients,
        actor=deleted_by,
    )

def notify_new_apparel_request(request_obj, requested_by):
    admins = User.objects.filter(role="admin")
    logistics = User.objects.filter(role="logistics")
    recipients = admins | logistics
    send_notification(
        title="New Apparel Request",
        message=f"Apparel '{request_obj.apparel.name}' "
                f"({request_obj.quantity} {request_obj.size}) requested by {requested_by.full_name}",
        module="apparel",
        recipients=recipients,
        actor=requested_by,
    )
    # ✅ Player self-notification
    send_notification(
        title="Apparel Requested",
        message=f"You requested '{request_obj.apparel.name}' "
                f"({request_obj.quantity} {request_obj.size})",
        module="apparel",
        recipients=User.objects.filter(id=requested_by.id),
        actor=requested_by,
    )

def notify_apparel_delivered(request_obj, delivered_by):
    admins = User.objects.filter(role="admin")
    logistics = User.objects.filter(role="logistics")
    recipients = admins | logistics
    send_notification(
        title="Apparel Delivered",
        message=f"Apparel '{request_obj.apparel.name}' "
                f"({request_obj.quantity} {request_obj.size}) delivered to {request_obj.player_staff.full_name} "
                f"by {delivered_by.full_name}",
        module="apparel",
        recipients=recipients,
        actor=delivered_by,
    )
    # ✅ Player self-notification
    send_notification(
        title="Apparel Delivered",
        message=f"Your request for '{request_obj.apparel.name}' "
                f"({request_obj.quantity} {request_obj.size}) has been delivered by {delivered_by.full_name}",
        module="apparel",
        recipients=User.objects.filter(id=request_obj.player_staff.id),
        actor=delivered_by,
    )


def notify_facility_added(facility, added_by):
    admins = User.objects.filter(role="admin")
    staff = User.objects.filter(role="staff")
    recipients = admins | staff
    send_notification(
        title="New Facility Added",
        message=f"Facility '{facility.name}' at {facility.location} was added by {added_by.full_name}",
        module="facility",
        recipients=recipients,
        actor=added_by
    )

def notify_facility_edited(facility, edited_by, field_name=None):
    admins = User.objects.filter(role="admin")
    staff = User.objects.filter(role="staff")
    coach = User.objects.filter(role="coach")
    recipients = admins | staff | coach
    send_notification(
        title=f"Facility {field_name or ''} Edited".strip(),
        message=f"Facility '{facility.name}' {field_name or ''} was updated by {edited_by.full_name}",
        module="facility",
        recipients=recipients,
        actor=edited_by
    )

def notify_facility_reserved(booking, reserved_by):
    admins = User.objects.filter(role="admin")
    staff = User.objects.filter(role="staff")
    coach = User.objects.filter(role="coach")
    recipients = admins | staff | coach
    send_notification(
        title="Facility Reserved",
        message=(
            f"Facility '{booking.facility.name}' reserved for {booking.date} "
            f"by {reserved_by.full_name} at {booking.facility.location}"
        ),
        module="facility",
        recipients=recipients,
        actor=reserved_by
    )

def notify_facility_deleted(facility_name, deleted_by):
    admins = User.objects.filter(role="admin")
    staff = User.objects.filter(role="staff")
    recipients = admins | staff
    send_notification(
        title="Facility Deleted",
        message=f"Facility '{facility_name}' was deleted by {deleted_by.full_name}",
        module="facility",
        recipients=recipients
    )


def notify_new_training_session(session, created_by):
    admins = User.objects.filter(role="admin")
    players = User.objects.filter(role="player")
    recipients = admins | players
    send_notification(
        title="New Training Session",
        # message=f"Session for {session.category} on {session.date} created by {created_by.full_name}",
        message = (
            f"Session for {session.category} on {session.date} "
            f"created by {created_by.full_name} "
            f"(Coach: {session.assigned_coach.full_name if session.assigned_coach else 'Not Assigned'})"
        ),
        module="training",
        recipients=recipients,
        actor=created_by
    )
 

def notify_training_plan_added(session, uploaded_by):
    admins = User.objects.filter(role="admin")
    registered_players = User.objects.filter(
        id__in=PlayerSessionRegistration.objects.filter(training_session=session).values_list("player_id", flat=True)
    )
    recipients = admins | registered_players
    coach_name = session.assigned_coach.full_name if session.assigned_coach else "No Coach"
    send_notification(
        title="Training Plan Added",
        message=(
            f"Training Plan added for {session.category} on {session.date} "
            f"by {uploaded_by.full_name}. Coach: {coach_name}"
        ),
        module="training",
        recipients=recipients,
        actor=uploaded_by
    )

def notify_player_joined(session, player):
    coach = session.assigned_coach
    if coach is not None:
        coach_name = session.assigned_coach.full_name if session.assigned_coach else "No Coach"
        send_notification(
            title=f"{player.full_name} Joined",
            message=f"{player.full_name} joined session {session.category} on {session.date} Coach: {coach_name}",
            module="training",
            recipients=User.objects.filter(id=coach.id),
            actor=player
        )
    coach_name = session.assigned_coach.full_name if session.assigned_coach else "No Coach"
    # self-notification for player (intentional)
    send_notification(
        title="Joined Session",
        message=f"{player.full_name} joined {session.category} on {session.date} Coach: {coach_name}",
        module="training",
        recipients=User.objects.filter(id=player.id)
    )

def notify_session_attendance(session):
    admins = User.objects.filter(role="admin")
    coach = session.assigned_coach
    players = User.objects.filter(
        id__in=session.registrations.values_list("player_id", flat=True)
    )
    total_present = session.attendance_records.filter(status="P").count()
    total_absent = session.attendance_records.filter(status="A").count()

    # 🔔 Admins
    send_notification(
        title="Session Attendance Summary",
        message=f"{total_present} present, {total_absent} absent in {session.category} on {session.date}",
        module="training",
        recipients=admins,
    )

    # 🔔 Coach
    if coach:
        send_notification(
            title="Session Attendance Summary",
            message=f"{total_present} present, {total_absent} absent in your session {session.category} on {session.date}",
            module="training",
            recipients=User.objects.filter(id=coach.id),
        )

    # 🔔 Players individually

    for p in players:
        record = session.attendance_records.filter(participant=p).first()
        if not record:
            # if no record, treat as missed or "not marked"
            title = "Session Missed"
        elif record.status == "P":
            title = "Session Attended"
        elif record.status == "A":
            title = "Session Missed"
        else:
            title = "Attendance Not Marked"

        send_notification(
            title=title,
            message=f"{title}: {session.category} on {session.date} with {coach.full_name if coach else 'Coach'}",
            module="training",
            recipients=User.objects.filter(id=p.id),
        )