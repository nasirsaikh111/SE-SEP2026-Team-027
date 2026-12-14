import csv
from datetime import date, datetime
import re
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied
from apps.accounts.permissions import iic
from apps.accounts.models import MentorProfile, StudentProfile
from apps.assistant_ai.models import MatchSuggestionAudit
from .models import MentoringRequest, AvailabilityCheck, Mentorship, Goal, Meeting, Feedback, Outcome, Notification, AuditLog, Alert
from .serializers import RequestSerializer, AvailabilitySerializer, PairSerializer, GoalSerializer, MeetingSerializer, FeedbackSerializer, OutcomeSerializer, NotificationSerializer
from .services import send_availability, respond_availability, approve_match, close_mentorship, log, inform
from .workflow import OPEN_STATUSES


def require_iic(u):
    if not iic(u): raise PermissionDenied('IIC administrator only.')

def require_student(u):
    if u.role != 'STUDENT' or not hasattr(u,'student_profile') or u.student_profile.approval_status != 'APPROVED':
        raise PermissionDenied('IIC-approved student only.')
    # Only Degree-level students can request mentoring
    if u.student_profile.level != 'DEGREE':
        raise PermissionDenied('Sangam mentoring is open to IITM BS Degree-level students only.')

def pair_for_user(pk,u,only_active=False):
    pair=get_object_or_404(Mentorship,pk=pk)
    if not iic(u) and u.pk not in (pair.student_id,pair.mentor_id):raise PermissionDenied('Not your mentorship.')
    if only_active and pair.status!='ACTIVE':raise ValidationError('Mentorship is closed.')
    return pair

def request_queryset():
    return (MentoringRequest.objects.select_related('student__student_profile', 'preferred_mentor__mentor_profile')
            .prefetch_related('availability_checks', 'mentorships'))

def pair_queryset():
    return (Mentorship.objects.select_related('student', 'mentor__mentor_profile', 'request')
            .prefetch_related('goals', 'meetings', 'outcomes', 'alerts'))

@api_view(['GET','POST'])
@permission_classes([IsAuthenticated])
def requests(request):
    if request.method=='GET':
        qs=request_queryset() if iic(request.user) else request_queryset().filter(student=request.user)
        queue = request.query_params.get('queue')
        if queue == 'review':
            qs = qs.filter(status__in=OPEN_STATUSES)
        elif queue == 'waiting':
            qs = qs.filter(status='WAITING')
        elif request.query_params.get('status'):
            statuses = [s.strip().upper() for s in request.query_params['status'].split(',') if s.strip()]
            if statuses:
                qs = qs.filter(status__in=statuses)
        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(domain__icontains=search)
                | Q(problem_statement__icontains=search)
                | Q(student__first_name__icontains=search)
                | Q(student__last_name__icontains=search)
                | Q(student__email__icontains=search)
            )
        data = RequestSerializer(qs.order_by('-submitted_at')[:200], many=True, context={'request': request}).data
        return Response({'count': len(data), 'next': None, 'previous': None, 'results': data})
    require_student(request.user)
    if Mentorship.objects.filter(student=request.user,status='ACTIVE').exists():
        raise ValidationError('Student already has an active mentorship.')
    serializer=RequestSerializer(data=request.data, context={'request': request})
    serializer.is_valid(raise_exception=True)
    with transaction.atomic():
        if MentoringRequest.objects.filter(student=request.user,status__in=['SUBMITTED','UNDER_REVIEW','WAITING']).exists():
            raise ValidationError('Only one open request is allowed.')
        obj=serializer.save(student=request.user)
        log(request.user,'REQUEST_CREATED',obj)
    return Response(RequestSerializer(obj, context={'request': request}).data,status=201)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def withdraw_request(request,pk):
    require_student(request.user)
    with transaction.atomic():
        obj=get_object_or_404(MentoringRequest.objects.select_for_update(),pk=pk,student=request.user)
        if obj.status not in ('SUBMITTED','UNDER_REVIEW','WAITING'):
            raise ValidationError('Only open requests may be withdrawn.')
        obj.status='WITHDRAWN';obj.save(update_fields=['status','updated_at'])
        AvailabilityCheck.objects.filter(request=obj,status='PENDING').update(status='EXPIRED')
        log(request.user,'REQUEST_WITHDRAWN',obj)
    return Response({'id':obj.pk,'status':obj.status})

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def suggestions(request,pk):
    """Legacy route; same engine as GET /api/v1/requests/{id}/suggestions/ (KAN-46)."""
    require_iic(request.user)
    from apps.assistant_ai.views import suggestions_response
    return suggestions_response(request,pk)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def check_availability(request,pk):
    require_iic(request.user)
    try: mentor_id=int(request.data.get('mentor_id'))
    except (TypeError,ValueError):raise ValidationError({'mentor_id':'Valid mentor ID required.'})
    obj=get_object_or_404(MentoringRequest,pk=pk)
    check=send_availability(request_id=obj.pk,mentor_id=mentor_id,actor=request.user)
    return Response(AvailabilitySerializer(check).data,status=201)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def availability_inbox(request):
    if request.user.role != 'MENTOR' and not iic(request.user):raise PermissionDenied('Mentors only.')
    qs=AvailabilityCheck.objects.select_related('request', 'mentor__mentor_profile').all() if iic(request.user) else AvailabilityCheck.objects.select_related('request', 'mentor__mentor_profile').filter(mentor=request.user)
    raw_status = request.query_params.get('status')
    if raw_status:
        statuses = [s.strip().upper() for s in raw_status.split(',') if s.strip()]
        if statuses:
            qs = qs.filter(status__in=statuses)
    data = AvailabilitySerializer(qs.order_by('-sent_at')[:100], many=True, context={'request': request}).data
    return Response({'count': len(data), 'next': None, 'previous': None, 'results': data})

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def availability_respond(request,pk):
    if request.user.role!='MENTOR' or not hasattr(request.user,'mentor_profile') or not request.user.mentor_profile.is_verified:
        raise PermissionDenied('Verified mentor required.')
    obj=respond_availability(check_id=pk,mentor=request.user,decision=request.data.get('decision'),reason=request.data.get('reason',''))
    return Response(AvailabilitySerializer(obj).data)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def approve(request,pk):
    require_iic(request.user)
    pair=approve_match(check_id=pk,actor=request.user)
    return Response(PairSerializer(pair,context={'request':request}).data,status=201)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def mentorships(request):
    u=request.user
    qs=pair_queryset().all() if iic(u) else pair_queryset().filter(Q(student=u)|Q(mentor=u))
    raw_status = request.query_params.get('status')
    if raw_status:
        statuses = [s.strip().upper() for s in raw_status.split(',') if s.strip()]
        if statuses:
            qs = qs.filter(status__in=statuses)
    data = PairSerializer(qs.order_by('-started_at')[:200], many=True, context={'request': request}).data
    return Response({'count': len(data), 'next': None, 'previous': None, 'results': data})

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def close(request,pk):
    require_iic(request.user)
    reason=str(request.data.get('reason','')).strip()
    obj=close_mentorship(pair_id=pk,actor=request.user,reason=reason)
    return Response({'id':obj.pk,'status':obj.status})

@api_view(['GET','POST'])
@permission_classes([IsAuthenticated])
def goals(request,pk):
    pair=pair_for_user(pk,request.user,only_active=request.method=='POST')
    if request.method=='GET':return Response(GoalSerializer(pair.goals.order_by('slot'),many=True).data)
    if request.user.pk not in (pair.student_id,pair.mentor_id):raise PermissionDenied('Pair participant only.')
    data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
    with transaction.atomic():
        Mentorship.objects.select_for_update().get(pk=pair.pk)
        if pair.goals.count()>=3:raise ValidationError('Maximum three shared goals.')
        used_slots = set(pair.goals.values_list('slot', flat=True))
        if data.get('slot') in (None, ''):
            free = next((n for n in (1, 2, 3) if n not in used_slots), None)
            if free is not None:
                data['slot'] = free
        s=GoalSerializer(data=data);s.is_valid(raise_exception=True)
        if s.validated_data['slot'] in used_slots:raise ValidationError('Goal slot already used.')
        obj=s.save(mentorship=pair,completed=False)
    return Response(GoalSerializer(obj).data,status=201)

@api_view(['PATCH'])
@permission_classes([IsAuthenticated])
def goal_complete(request,pk):
    goal=get_object_or_404(Goal,pk=pk)
    pair_for_user(goal.mentorship_id,request.user,only_active=True)
    if request.user.pk not in (goal.mentorship.student_id,goal.mentorship.mentor_id):raise PermissionDenied('Pair participant only.')
    value=request.data.get('completed')
    if not isinstance(value,bool):raise ValidationError('completed must be boolean.')
    goal.completed=value;goal.completed_at=timezone.now() if value else None;goal.save(update_fields=['completed','completed_at'])
    return Response(GoalSerializer(goal).data)

@api_view(['PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def goal_detail(request, pk):
    goal = get_object_or_404(Goal, pk=pk)
    pair_for_user(goal.mentorship_id, request.user, only_active=True)
    if request.user.pk not in (goal.mentorship.student_id, goal.mentorship.mentor_id):
        raise PermissionDenied('Pair participant only.')
    if request.method == 'DELETE':
        slot = goal.slot
        mentorship = goal.mentorship
        goal.delete()
        log(request.user, 'GOAL_DELETED', mentorship, {'slot': slot})
        return Response(status=204)

    update_fields = []
    if 'title' in request.data:
        title = request.data.get('title')
        if not isinstance(title, str) or not title.strip():
            raise ValidationError({'title': 'Goal title is required.'})
        if len(title.strip()) > 250:
            raise ValidationError({'title': 'Goal title must be at most 250 characters.'})
        goal.title = title.strip()
        update_fields.append('title')
    if 'target_date' in request.data:
        raw_date = request.data.get('target_date')
        try:
            goal.target_date = date.fromisoformat(str(raw_date).strip())
        except ValueError:
            raise ValidationError({'target_date': 'Enter a valid target date in YYYY-MM-DD format.'})
        update_fields.append('target_date')
    if 'completed' in request.data:
        value = request.data.get('completed')
        if not isinstance(value, bool):
            raise ValidationError({'completed': 'completed must be boolean.'})
        goal.completed = value
        goal.completed_at = timezone.now() if value else None
        update_fields.extend(['completed', 'completed_at'])
    if update_fields:
        goal.save(update_fields=update_fields)
        log(request.user, 'GOAL_UPDATED', goal.mentorship, {'slot': goal.slot})
    return Response(GoalSerializer(goal).data)

@api_view(['GET','POST'])
@permission_classes([IsAuthenticated])
def meetings(request,pk):
    pair=pair_for_user(pk,request.user,only_active=request.method=='POST')
    if request.method=='GET':return Response(MeetingSerializer(pair.meetings.all(),many=True).data)
    if request.user.pk not in (pair.student_id,pair.mentor_id):raise PermissionDenied('Pair participant only.')
    s=MeetingSerializer(data=request.data);s.is_valid(raise_exception=True)
    obj=s.save(mentorship=pair,logged_by=request.user,mentor_confirmed=(request.user.pk==pair.mentor_id))
    return Response(MeetingSerializer(obj).data,status=201)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def confirm_meeting(request,pk):
    meeting=get_object_or_404(Meeting,pk=pk)
    pair_for_user(meeting.mentorship_id,request.user,only_active=True)
    if request.user.pk!=meeting.mentorship.mentor_id:raise PermissionDenied('Mentor confirms meetings.')
    meeting.mentor_confirmed=True;meeting.save(update_fields=['mentor_confirmed'])
    return Response(MeetingSerializer(meeting).data)

@api_view(['GET','POST'])
@permission_classes([IsAuthenticated])
def feedback(request,pk):
    pair=pair_for_user(pk,request.user,only_active=False)
    if request.method=='GET':
        qs=pair.feedback.all() if iic(request.user) else pair.feedback.filter(author=request.user)
        return Response(FeedbackSerializer(qs,many=True).data)
    if request.user.pk not in (pair.student_id,pair.mentor_id):raise PermissionDenied('Pair participant only.')
    s=FeedbackSerializer(data=request.data);s.is_valid(raise_exception=True)
    obj=s.save(mentorship=pair,author=request.user)
    log(request.user,'FEEDBACK_SUBMITTED',obj,{'kind':obj.kind})
    return Response(FeedbackSerializer(obj).data,status=201)

@api_view(['GET','POST'])
@permission_classes([IsAuthenticated])
def outcomes(request,pk):
    pair=pair_for_user(pk,request.user,only_active=False)
    if request.method=='GET':return Response(OutcomeSerializer(pair.outcomes.all(),many=True).data)
    if request.user.pk!=pair.student_id:raise PermissionDenied('Student records their own outcomes.')
    s=OutcomeSerializer(data=request.data);s.is_valid(raise_exception=True)
    obj=s.save(mentorship=pair)
    return Response(OutcomeSerializer(obj).data,status=201)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def notifications(request):
    qs = request.user.sangam_notifications.all().order_by('-created_at')[:100]
    data = NotificationSerializer(qs, many=True).data
    return Response({'count': len(data), 'next': None, 'previous': None, 'results': data})

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def notification_read(request,pk):
    obj=get_object_or_404(Notification,pk=pk,recipient=request.user)
    obj.is_read=True;obj.save(update_fields=['is_read'])
    return Response({'id':pk,'is_read':True})

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def insights(request):
    """KAN-58: participation, effectiveness and at-risk count (aggregates only)."""
    require_iic(request.user)
    from apps.assistant_ai.views import insights as ai_insights
    return ai_insights(request._request)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def alerts(request):
    require_iic(request.user)
    include_resolved = str(request.query_params.get('include_resolved', '')).lower() in ('1', 'true', 'yes')
    qs = Alert.objects.select_related('mentorship__student', 'mentorship__mentor').all()
    if not include_resolved:
        qs = qs.filter(resolved_at__isnull=True)
    rows = []
    for a in qs.order_by('-created_at')[:100]:
        s = a.mentorship.student
        m = a.mentorship.mentor
        rows.append({
            'id': a.pk,
            'mentorship_id': a.mentorship_id,
            'kind': a.kind,
            'kind_label': a.get_kind_display(),
            'period_start': str(a.period_start),
            'created_at': a.created_at.isoformat() if a.created_at else '',
            'resolved_at': a.resolved_at.isoformat() if a.resolved_at else None,
            'student_name': s.get_full_name() or s.email.split('@')[0],
            'mentor_name': m.get_full_name() or m.email.split('@')[0],
        })
    return Response(rows)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def audit_events(request):
    require_iic(request.user)
    qs = AuditLog.objects.select_related('actor').all().order_by('-created_at')
    data = [{'id': x.pk, 'actor_id': x.actor_id, 'actor_email': x.actor.email if x.actor else None, 'actor_role': getattr(x.actor, 'role', 'SYSTEM') if x.actor else 'SYSTEM', 'action': x.action, 'entity_type': x.entity_type, 'entity_id': x.entity_id, 'at': x.created_at.isoformat() if x.created_at else '', 'details': x.details or {}} for x in qs[:200]]
    return Response({'count': len(data), 'next': None, 'previous': None, 'results': data})

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def export_csv(request):
    require_iic(request.user)
    response=HttpResponse(content_type='text/csv')
    response['Content-Disposition']='attachment; filename="sangam_pairs.csv"'
    writer=csv.writer(response);writer.writerow(['mentorship_id','status','student_id','mentor_id','meetings','outcomes'])
    for p in Mentorship.objects.annotate(n_meetings=Count('meetings',distinct=True),n_outcomes=Count('outcomes',distinct=True)):
        writer.writerow([p.pk,p.status,p.student_id,p.mentor_id,p.n_meetings,p.n_outcomes])
    return response

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def availability_detail(request,pk):
    check=get_object_or_404(AvailabilityCheck.objects.select_related('request'),pk=pk)
    if not iic(request.user) and check.mentor_id!=request.user.pk:
        raise PermissionDenied('Not your availability check.')
    r=check.request
    def redact_personal_contact(text):
        text = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '[email redacted]', text or '')
        return re.sub(r'(?<!\d)(?:\+?\d[\d \-.]{8,}\d)(?!\d)', '[phone redacted]', text)
    return Response({'id':check.pk,'status':check.status,'expires_at':check.expires_at,
                     'request':{'id':r.pk,'pathway':r.pathway,'domain':r.domain,
                                'background':redact_personal_contact(r.background),
                                'problem_statement':redact_personal_contact(r.problem_statement)},
                     'student_identity_visible':False})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def request_detail(request, pk):
    obj = get_object_or_404(request_queryset(), pk=pk)
    if not iic(request.user) and obj.student_id != request.user.pk:
        raise PermissionDenied('Not your request.')
    data = RequestSerializer(obj, context={'request': request}).data
    timeline = [{
        'id': f'sub-{obj.pk}',
        'event': 'SUBMITTED',
        'label': 'Request submitted',
        'actor_role': 'STUDENT',
        'note': f'{obj.domain} mentorship request received by IIC.',
        'created_at': obj.submitted_at.isoformat(),
    }]
    for c in obj.availability_checks.select_related('mentor').order_by('sent_at'):
        mentor_label = c.mentor.get_full_name() if iic(request.user) else 'A verified alumnus'
        timeline.append({
            'id': f'chk-sent-{c.pk}',
            'event': 'AVAILABILITY_SENT',
            'label': 'Mentor availability check sent',
            'actor_role': 'ADMIN',
            'note': f'Asked {mentor_label} for availability.' if iic(request.user) else 'IIC contacted a matching alumni mentor.',
            'created_at': c.sent_at.isoformat(),
        })
        if c.responded_at:
            timeline.append({
                'id': f'chk-resp-{c.pk}',
                'event': f'AVAILABILITY_{c.status}',
                'label': 'Mentor confirmed availability' if c.status in ('CONFIRMED', 'USED') else 'Mentor declined request',
                'actor_role': 'MENTOR',
                'note': c.reason or ('Ready for final IIC approval.' if c.status in ('CONFIRMED', 'USED') else 'Looking for another suitable mentor.'),
                'created_at': c.responded_at.isoformat(),
            })
    pair = obj.mentorships.order_by('-started_at').first()
    if pair:
        timeline.append({
            'id': f'pair-{pair.pk}',
            'event': 'MATCH_APPROVED',
            'label': 'Mentorship approved',
            'actor_role': 'ADMIN',
            'note': 'IIC finalized the pairing and opened the workspace.',
            'created_at': pair.started_at.isoformat(),
        })
        if pair.closed_at:
            timeline.append({
                'id': f'pair-closed-{pair.pk}',
                'event': 'MENTORSHIP_CLOSED',
                'label': 'Mentorship completed',
                'actor_role': 'ADMIN',
                'note': pair.closing_reason,
                'created_at': pair.closed_at.isoformat(),
            })
    timeline.sort(key=lambda item: item['created_at'])
    data['timeline'] = timeline
    data['availability_checks'] = AvailabilitySerializer(obj.availability_checks.all(), many=True, context={'request': request}).data if iic(request.user) else None
    return Response(data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def transition(request, pk):
    require_iic(request.user)
    with transaction.atomic():
        obj = get_object_or_404(MentoringRequest.objects.select_for_update(), pk=pk)
        to_status = str(request.data.get('to_status', '')).strip().upper()
        note = str(request.data.get('note') or request.data.get('reason') or '').strip()
        if to_status not in MentoringRequest.Status.values:
            raise ValidationError({'to_status': f'Invalid status. Must be one of: {", ".join(MentoringRequest.Status.values)}.'})
        if to_status == MentoringRequest.Status.MATCHED:
            raise ValidationError({'to_status': 'Use availability approval to match a request.'})
        if obj.status in (MentoringRequest.Status.MATCHED, MentoringRequest.Status.WITHDRAWN, MentoringRequest.Status.CLOSED):
            raise ValidationError('Matched, withdrawn, or closed requests cannot be transitioned.')
        if to_status == MentoringRequest.Status.CLOSED and not note:
            raise ValidationError({'note': 'A reason is required when closing a request.'})
        obj.status = to_status
        obj.save(update_fields=['status', 'updated_at'])
        if to_status in (MentoringRequest.Status.CLOSED, MentoringRequest.Status.WITHDRAWN):
            AvailabilityCheck.objects.filter(request=obj, status='PENDING').update(status='EXPIRED')
        log(request.user, 'REQUEST_STATUS_UPDATED', obj, {'to_status': to_status, 'note': note})
    return Response(RequestSerializer(request_queryset().get(pk=pk), context={'request': request}).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def assess(request, pk):
    require_iic(request.user)
    get_object_or_404(MentoringRequest, pk=pk)
    return Response({'suggested': 'MEDIUM', 'reason': 'Standard request assessment', 'effective': 'MEDIUM'})


@api_view(['PATCH'])
@permission_classes([IsAuthenticated])
def priority_override(request, pk):
    require_iic(request.user)
    get_object_or_404(MentoringRequest, pk=pk)
    priority = request.data.get('priority', 'MEDIUM')
    reason = request.data.get('reason', '')
    return Response({'suggested': 'MEDIUM', 'override': priority, 'override_reason': reason, 'effective': priority or 'MEDIUM'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def mentorship_detail(request, pk):
    pair_for_user(pk, request.user)
    pair = pair_queryset().get(pk=pk)
    data = PairSerializer(pair, context={'request': request}).data
    timeline = [{
        'type': 'status',
        'event': 'MATCH_APPROVED',
        'title': 'Mentorship started',
        'detail': f'IIC approved pairing for {pair.request.domain}.',
        'at': pair.started_at.isoformat(),
    }]
    for m in pair.meetings.all():
        timeline.append({
            'type': 'meeting',
            'event': f'MEETING_{m.status}',
            'title': f'Session {m.get_status_display().lower()} ({m.duration_minutes} min)',
            'detail': 'Confirmed by mentor' if m.mentor_confirmed else 'Logged in workspace',
            'at': f'{m.session_date.isoformat()}T12:00:00Z',
        })
    for g in pair.goals.all():
        if g.completed and g.completed_at:
            timeline.append({
                'type': 'goal',
                'event': 'GOAL_COMPLETED',
                'title': 'Goal completed',
                'detail': g.title,
                'at': g.completed_at.isoformat(),
            })
    for o in pair.outcomes.all():
        timeline.append({
            'type': 'outcome',
            'event': 'OUTCOME_RECORDED',
            'title': o.get_kind_display(),
            'detail': o.note or 'Milestone achieved',
            'at': f'{o.achieved_on.isoformat()}T12:00:00Z',
        })
    if pair.closed_at:
        timeline.append({
            'type': 'status',
            'event': 'MENTORSHIP_CLOSED',
            'title': 'Mentorship concluded',
            'detail': pair.closing_reason,
            'at': pair.closed_at.isoformat(),
        })
    timeline.sort(key=lambda item: item['at'], reverse=True)
    data['timeline'] = timeline
    data['approved_at'] = pair.started_at
    return Response(data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def reassign(request, pk):
    require_iic(request.user)
    reason = str(request.data.get('reason', '')).strip()
    if not reason:
        raise ValidationError({'reason': 'Reason is required for reassignment.'})
    with transaction.atomic():
        pair = get_object_or_404(Mentorship.objects.select_for_update(), pk=pk)
        if pair.status != Mentorship.Status.ACTIVE:
            raise ValidationError('Only an active mentorship can be reassigned.')
        pair.status = Mentorship.Status.CLOSED
        pair.closing_reason = reason if 'reassign' in reason.lower() else f'Reassigned: {reason}'
        pair.closed_at = timezone.now()
        pair.save(update_fields=['status', 'closing_reason', 'closed_at'])
        req = pair.request
        req.status = MentoringRequest.Status.WAITING
        req.save(update_fields=['status', 'updated_at'])
        log(request.user, 'MENTORSHIP_REASSIGNED', pair, {'reason': reason})
        inform(pair.student, 'Mentorship reassignment', 'IIC closed this pairing and reopened your request to find a new mentor.')
        inform(pair.mentor, 'Mentorship ended', 'IIC has closed this mentorship pairing for reassignment.')
    return Response(RequestSerializer(request_queryset().get(pk=req.pk), context={'request': request}).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_meetings(request):
    u = request.user
    qs = Meeting.objects.select_related('mentorship')
    if not iic(u):
        qs = qs.filter(Q(mentorship__student=u) | Q(mentorship__mentor=u))
    raw_status = request.query_params.get('status')
    if raw_status:
        statuses = [s.strip().upper() for s in raw_status.split(',') if s.strip()]
        if statuses:
            qs = qs.filter(status__in=statuses)
    data = MeetingSerializer(qs.order_by('-session_date')[:100], many=True).data
    return Response({'count': len(data), 'next': None, 'previous': None, 'results': data})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def notifications_read_all(request):
    updated = request.user.sangam_notifications.filter(is_read=False).update(is_read=True)
    return Response({'updated': updated})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def alert_resolve(request, pk):
    require_iic(request.user)
    alert = get_object_or_404(Alert, pk=pk)
    if alert.resolved_at is None:
        alert.resolved_at = timezone.now()
        alert.save(update_fields=['resolved_at'])
        log(request.user, 'ALERT_RESOLVED', alert, {'kind': alert.kind})
    return Response({'id': alert.pk, 'resolved_at': alert.resolved_at})



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def calendar_status(request):
    return Response({
        'configured': False,
        'status': 'DISCONNECTED',
        'google_email': '',
        'connected_at': None
    })

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def calendar_connect(request):
    return Response({'authorization_url': ''})

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def calendar_disconnect(request):
    return Response({
        'configured': False,
        'status': 'DISCONNECTED',
        'google_email': '',
        'connected_at': None
    })

def _parse_meeting_fields(data, default_date=None, default_duration=None):
    raw_date = data.get('session_date') or data.get('date')
    if raw_date is not None and raw_date != '':
        if isinstance(raw_date, date) and not isinstance(raw_date, datetime):
            parsed_date = raw_date
        else:
            try:
                parsed_date = date.fromisoformat(str(raw_date).strip())
            except ValueError:
                raise ValidationError({'session_date': 'Enter a valid date in YYYY-MM-DD format.'})
    else:
        parsed_date = default_date

    start_t = data.get('start_time')
    end_t = data.get('end_time')
    if 'duration_minutes' in data and data.get('duration_minutes') not in (None, ''):
        raw_dur = data.get('duration_minutes')
        if isinstance(raw_dur, bool):
            raise ValidationError({'duration_minutes': 'Meeting duration must be between 1 and 720 minutes.'})
        try:
            duration = int(raw_dur)
        except (TypeError, ValueError):
            raise ValidationError({'duration_minutes': 'Meeting duration must be a whole number of minutes.'})
    elif start_t and end_t:
        try:
            sh, sm = (int(x) for x in str(start_t).split(':')[:2])
            eh, em = (int(x) for x in str(end_t).split(':')[:2])
        except (TypeError, ValueError):
            raise ValidationError({'start_time': 'Enter valid start and end times (HH:MM).'})
        duration = (eh * 60 + em) - (sh * 60 + sm)
        if duration < 1 or duration > 720:
            raise ValidationError({'end_time': 'End time must be after start time (1–720 minutes).'})
    else:
        duration = default_duration

    if duration is None or duration < 1 or duration > 720:
        raise ValidationError({'duration_minutes': 'Meeting duration must be between 1 and 720 minutes.'})
    return parsed_date, duration


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def schedule_meeting(request, pk):
    pair = pair_for_user(pk, request.user, only_active=True)
    session_date, duration = _parse_meeting_fields(
        request.data, default_date=timezone.localdate(), default_duration=60
    )
    meeting = Meeting.objects.create(
        mentorship=pair,
        session_date=session_date,
        duration_minutes=duration,
        status='HELD',
        logged_by=request.user,
        mentor_confirmed=(request.user.pk == pair.mentor_id)
    )
    log(request.user, 'MEETING_SCHEDULED', meeting)
    return Response(MeetingSerializer(meeting).data, status=201)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def reschedule_meeting(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    pair_for_user(meeting.mentorship_id, request.user, only_active=True)
    session_date, duration = _parse_meeting_fields(
        request.data, default_date=meeting.session_date, default_duration=meeting.duration_minutes
    )
    meeting.session_date = session_date
    meeting.duration_minutes = duration
    meeting.save()
    log(request.user, 'MEETING_RESCHEDULED', meeting)
    return Response(MeetingSerializer(meeting).data)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def cancel_meeting(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    pair_for_user(meeting.mentorship_id, request.user, only_active=False)
    meeting.status = 'CANCELLED'
    meeting.save(update_fields=['status'])
    log(request.user, 'MEETING_CANCELLED', meeting)
    return Response(MeetingSerializer(meeting).data)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def record_meeting(request, pk):
    meeting = get_object_or_404(Meeting, pk=pk)
    pair_for_user(meeting.mentorship_id, request.user, only_active=False)
    new_status = request.data.get('status', 'HELD').upper()
    if new_status in ('HELD', 'NO_SHOW'):
        meeting.status = new_status
        meeting.mentor_confirmed = (request.user.pk == meeting.mentorship.mentor_id)
        meeting.save(update_fields=['status', 'mentor_confirmed'])
        log(request.user, 'MEETING_RECORDED', meeting, {'status': new_status})
    return Response(MeetingSerializer(meeting).data)


@api_view(['GET'])
@permission_classes([AllowAny])
def public_stats(request):
    """Non-PII aggregate metrics and public verified mentor highlights for the Sangam landing page."""
    verified_mentors = MentorProfile.objects.select_related('user').filter(
        is_verified=True, is_discoverable=True, user__is_active=True, user__role='MENTOR'
    ).order_by('-experience_years', 'user_id')

    featured = []
    for m in verified_mentors[:6]:
        featured.append({
            'id': m.user_id,
            'name': m.user.get_full_name() or m.user.first_name,
            'current_role': m.current_role,
            'company': m.company,
            'domain': m.domain,
            'specialty': m.specialty,
            'experience_years': m.experience_years,
            'skills': (m.skills or [])[:4],
            'graduation_year': m.graduation_year,
        })

    domains = list(
        MentorProfile.objects.filter(is_verified=True, is_discoverable=True)
        .values('domain')
        .annotate(mentors=Count('id'))
        .order_by('-mentors', 'domain')
    )

    return Response({
        'verified_mentors': MentorProfile.objects.filter(is_verified=True).count(),
        'approved_students': StudentProfile.objects.filter(approval_status='APPROVED').count(),
        'mentorships_total': Mentorship.objects.count(),
        'active_mentorships': Mentorship.objects.filter(status='ACTIVE').count(),
        'meetings_held': Meeting.objects.filter(status='HELD').count(),
        'outcomes_recorded': Outcome.objects.count(),
        'domains': domains,
        'featured_mentors': featured,
    })
