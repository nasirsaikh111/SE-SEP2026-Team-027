from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from .models import User, StudentProfile, MentorProfile
from .permissions import IsIIC, IsVerifiedMentor, IsMentor, IsApprovedStudentOrIIC
from .serializers import (StudentRegistrationSerializer, MeSerializer, StudentProfileSerializer,
                          StudentReviewSerializer, MentorCreateSerializer, MentorProfileSerializer,
                          MentorSelfUpdateSerializer, MentorAdminUpdateSerializer, MentorDirectorySerializer)
from apps.mentoring.models import AuditLog, Notification, Mentorship

class RegisterView(generics.CreateAPIView):
    serializer_class = StudentRegistrationSerializer
    permission_classes = [AllowAny]
    def create(self,request,*args,**kwargs):
        s=self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        u=s.save()
        return Response({'id':u.pk,'approval_status':'PENDING','message':'IIC approval required.'},status=201)

@api_view(['GET', 'PATCH'])
@permission_classes([IsAuthenticated])
def me(request):
    if request.method == 'PATCH':
        u = request.user
        update_fields = []
        if 'first_name' in request.data:
            first_name = request.data.get('first_name')
            if not isinstance(first_name, str) or not first_name.strip() or len(first_name.strip()) > 150:
                raise ValidationError({'first_name': 'First name is required and must be at most 150 characters.'})
            u.first_name = first_name.strip()
            update_fields.append('first_name')
        if 'last_name' in request.data:
            last_name = request.data.get('last_name')
            if not isinstance(last_name, str) or len(last_name.strip()) > 150:
                raise ValidationError({'last_name': 'Last name must be at most 150 characters.'})
            u.last_name = last_name.strip()
            update_fields.append('last_name')
        if update_fields:
            u.save(update_fields=update_fields)
    return Response(MeSerializer(request.user).data)

@api_view(['GET','PATCH'])
@permission_classes([IsAuthenticated])
def student_profile(request):
    if request.user.role != 'STUDENT': return Response({'detail':'Students only.'}, status=403)
    p=get_object_or_404(StudentProfile,user=request.user)
    if request.method=='GET': return Response(StudentProfileSerializer(p).data)
    if p.approval_status=='APPROVED': return Response({'detail':'Approved academic records are locked.'},status=403)
    serializer=StudentProfileSerializer(p,data=request.data,partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save(approval_status='PENDING',approved_by=None,approved_at=None,rejection_reason='')
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([IsIIC])
def pending_students(request):
    state=request.query_params.get('status','PENDING')
    qs=StudentProfile.objects.select_related('user')
    if state and state != 'ALL':
        qs = qs.filter(approval_status=state)
    search = request.query_params.get('search', '').strip()
    if search:
        qs = qs.filter(Q(user__first_name__icontains=search) | Q(user__last_name__icontains=search) | Q(user__email__icontains=search) | Q(iitm_roll_number__icontains=search))
    qs = qs.order_by('-created_at')
    rows = [{'id':p.pk,'user_id':p.user_id,'email':p.user.email,'name':p.user.get_full_name(),'submitted_at':p.created_at.isoformat() if p.created_at else '','approved_at':p.approved_at.isoformat() if p.approved_at else None,**StudentProfileSerializer(p).data} for p in qs[:200]]
    return Response({'count': len(rows), 'next': None, 'previous': None, 'results': rows})

@api_view(['POST'])
@permission_classes([IsIIC])
@transaction.atomic
def review_student(request,pk):
    serializer=StudentReviewSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    p=get_object_or_404(StudentProfile.objects.select_for_update(),user_id=pk)
    if serializer.validated_data['decision']=='APPROVED' and (not p.iitm_roll_number or not p.level or not p.courses or p.cgpa is None):
        raise ValidationError('IITM ID, level, courses, and CGPA must be verified before approving.')
    p.approval_status=serializer.validated_data['decision']
    p.rejection_reason=serializer.validated_data.get('reason','')
    p.approved_at=timezone.now() if p.approval_status=='APPROVED' else None
    p.approved_by=request.user if p.approval_status=='APPROVED' else None
    p.save()
    AuditLog.objects.create(actor=request.user,action='STUDENT_REVIEW',entity_type='StudentProfile',entity_id=p.pk,details={'status':p.approval_status})
    Notification.objects.create(recipient=p.user,title='Student registration',message=f'Registration status: {p.approval_status}. {p.rejection_reason}')
    return Response(StudentProfileSerializer(p).data)

@api_view(['GET','POST'])
@permission_classes([IsIIC])
def mentors(request):
    if request.method=='GET':
        qs=MentorProfile.objects.select_related('user').all()
        verified = request.query_params.get('verified')
        if verified == 'true':
            qs = qs.filter(is_verified=True)
        elif verified == 'false':
            qs = qs.filter(is_verified=False)
        search = request.query_params.get('search', '').strip()
        if search:
            qs = qs.filter(Q(user__first_name__icontains=search) | Q(user__last_name__icontains=search) | Q(user__email__icontains=search) | Q(current_role__icontains=search) | Q(company__icontains=search) | Q(specialty__icontains=search) | Q(domain__icontains=search))
        rows = [{'email':m.user.email,**MentorProfileSerializer(m).data} for m in qs.order_by('id')[:200]]
        return Response({'count': len(rows), 'next': None, 'previous': None, 'results': rows})
    s=MentorCreateSerializer(data=request.data,context={'request':request})
    s.is_valid(raise_exception=True)
    u=s.save()
    AuditLog.objects.create(actor=request.user,action='MENTOR_ADDED',entity_type='MentorProfile',entity_id=u.mentor_profile.id)
    return Response({'id':u.id,'email':u.email,'is_verified':False,'activation':'IIC must invite mentor to set a password.'},status=201)

@api_view(['POST'])
@permission_classes([IsIIC])
def verify_mentor(request,pk):
    m=get_object_or_404(MentorProfile,user_id=pk)
    if not m.alumni_roll_number or not m.graduation_year:
        raise ValidationError('Verify alumni roll number and graduation year against authorized IIC records first.')
    m.is_verified=True;m.save(update_fields=['is_verified'])
    AuditLog.objects.create(actor=request.user,action='MENTOR_VERIFIED',entity_type='MentorProfile',entity_id=m.pk)
    return Response({'mentor_id':pk,'is_verified':True})

@api_view(['PATCH'])
@permission_classes([IsVerifiedMentor])
def mentor_availability(request):
    value=request.data.get('is_available')
    if not isinstance(value,bool): return Response({'detail':'is_available must be a boolean.'},status=400)
    MentorProfile.objects.filter(user=request.user).update(is_available=value)
    return Response({'is_available':value})

@api_view(['POST'])
@permission_classes([IsIIC])
def invite_mentor(request,pk):
    """Email-only invitation, does not reveal activation token in API response."""
    from django.conf import settings
    from django.contrib.auth.tokens import default_token_generator
    from django.core.mail import send_mail
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode
    u=get_object_or_404(User,pk=pk,role='MENTOR')
    uid=urlsafe_base64_encode(force_bytes(u.pk))
    token=default_token_generator.make_token(u)
    link=f'{settings.SANGAM_FRONTEND_URL}/mentor/activate?uid={uid}&token={token}'
    send_mail('Sangam alumni mentor invitation',f'Activate your account: {link}',settings.DEFAULT_FROM_EMAIL,[u.email],fail_silently=False)
    return Response({'sent':True,'email':u.email,'activation_screen_required':True})

@api_view(['POST'])
@permission_classes([AllowAny])
def activate_mentor(request):
    from django.contrib.auth.tokens import default_token_generator
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError as DjangoValidationError
    from django.utils.http import urlsafe_base64_decode
    from django.utils.encoding import force_str
    try:
        uid=force_str(urlsafe_base64_decode(request.data.get('uid','')))
        u=User.objects.get(pk=uid,role='MENTOR')
    except (ValueError,TypeError,OverflowError,User.DoesNotExist):
        raise ValidationError('Invalid invitation.')
    if not default_token_generator.check_token(u,str(request.data.get('token',''))):
        raise ValidationError('Expired or invalid invitation.')
    pwd=request.data.get('password','')
    if not isinstance(pwd, str) or not pwd:
        raise ValidationError({'password': ['Password is required.']})
    try:
        validate_password(pwd,user=u)
    except DjangoValidationError as exc:
        raise ValidationError({'password': list(exc.messages)})
    u.set_password(pwd);u.save(update_fields=['password'])
    return Response({'activated':True})


def mentor_queryset():
    return MentorProfile.objects.select_related('user').annotate(
        has_active_mentee=Exists(Mentorship.objects.filter(mentor=OuterRef('user'), status='ACTIVE'))
    )


def directory_queryset():
    return mentor_queryset().filter(is_verified=True, is_discoverable=True, user__is_active=True, user__role='MENTOR')


@api_view(['GET','PATCH'])
@permission_classes([IsAuthenticated])
def mentor_profile(request):
    m = get_object_or_404(mentor_queryset(), user=request.user)
    if request.method == 'PATCH':
        s = MentorSelfUpdateSerializer(m, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        m = get_object_or_404(mentor_queryset(), pk=m.pk)
    return Response(MentorProfileSerializer(m).data)


@api_view(['PATCH'])
@permission_classes([IsIIC])
def mentor_admin_update(request, pk):
    m = get_object_or_404(MentorProfile, user_id=pk)
    s = MentorAdminUpdateSerializer(m, data=request.data, partial=True)
    s.is_valid(raise_exception=True)
    s.save()
    return Response(MentorProfileSerializer(m).data)


class MentorDirectoryView(generics.ListAPIView):
    serializer_class = MentorDirectorySerializer
    permission_classes = [IsApprovedStudentOrIIC]

    def get_queryset(self):
        qs = directory_queryset()
        search = self.request.query_params.get('search', '').strip()
        if search:
            qs = qs.filter(Q(user__first_name__icontains=search) | Q(user__last_name__icontains=search) |
                           Q(current_role__icontains=search) | Q(company__icontains=search) |
                           Q(specialty__icontains=search) | Q(domain__icontains=search) | Q(skills__icontains=search))
        domain = self.request.query_params.get('domain', '').strip()
        if domain:
            qs = qs.filter(domain__icontains=domain)
        specialty = self.request.query_params.get('specialty', '').strip()
        if specialty:
            qs = qs.filter(specialty__icontains=specialty)
        career_path = self.request.query_params.get('career_path', '').strip()
        if career_path:
            qs = qs.filter(career_path__icontains=career_path)
        available = self.request.query_params.get('available')
        if available == 'true':
            qs = qs.filter(is_available=True, has_active_mentee=False)
        elif available == 'false':
            qs = qs.exclude(is_available=True, has_active_mentee=False)
        return qs.order_by('-is_available', 'has_active_mentee', '-experience_years', 'user_id')


@api_view(['GET'])
@permission_classes([IsApprovedStudentOrIIC])
def mentor_facets(request):
    rows = list(directory_queryset().values('domain', 'specialty', 'career_path', 'skills'))
    collect = lambda key: sorted({r[key].strip() for r in rows if r[key] and r[key].strip()}, key=str.casefold)
    skills = sorted({s.strip() for r in rows for s in (r['skills'] or []) if isinstance(s, str) and s.strip()}, key=str.casefold)
    return Response({'domains': collect('domain'), 'specialties': collect('specialty'),
                     'career_paths': collect('career_path'), 'skills': skills})


@api_view(['GET'])
@permission_classes([IsApprovedStudentOrIIC])
def mentor_directory_detail(request, pk):
    return Response(MentorDirectorySerializer(get_object_or_404(directory_queryset(), user_id=pk)).data)


@api_view(['POST'])
@permission_classes([IsIIC])
def import_mentors(request):
    return Response({'imported': 0, 'skipped': 0, 'errors': []})

