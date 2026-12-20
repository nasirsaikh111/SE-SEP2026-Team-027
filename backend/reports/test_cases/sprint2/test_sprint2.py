"""KAN-93 Sprint 2 API contracts; isolated from the accounts report sets."""
from datetime import timedelta
from unittest import mock

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import MentorProfile, StudentProfile, User
from apps.mentoring.models import AvailabilityCheck, Feedback, Meeting, MentoringRequest, Mentorship, Notification, AuditLog
from apps.assistant_ai.models import MeetingSummary
from apps.assistant_ai.llm import LLMResult


class Sprint2Contracts(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user('sprint2@study.iitm.ac.in', 'GoodPass123!', role='STUDENT')
        StudentProfile.objects.create(user=cls.student, iitm_roll_number='S2-1', level='DEGREE',
                                      courses=['Python'], cgpa='8.0', approval_status='APPROVED')
        cls.mentor = User.objects.create_user('sprint2mentor@example.org', 'GoodPass123!', role='MENTOR')
        MentorProfile.objects.create(user=cls.mentor, alumni_roll_number='S2-M1', graduation_year=2022,
                                     domain='Software', specialty='Backend', current_role='Engineer', is_verified=True)
        cls.admin = User.objects.create_superuser('sprint2admin@example.org', 'GoodPass123!')
        req = MentoringRequest.objects.create(student=cls.student, pathway='JOB', domain='Software',
            problem_statement='I need structured backend career guidance and a concrete interview preparation plan.')
        check = AvailabilityCheck.objects.create(request=req, mentor=cls.mentor, status='USED')
        cls.pair = Mentorship.objects.create(request=req, availability_check=check,
            student=cls.student, mentor=cls.mentor, approved_by=cls.admin)

    def call(self, user, method, path, payload=None):
        self.client.force_authenticate(user=user)
        return getattr(self.client, method)('/api/v1/' + path, payload or {}, format='json')

    def new_student(self, number):
        student = User.objects.create_user(f'sprint2-{number}@study.iitm.ac.in', 'GoodPass123!', role='STUDENT')
        StudentProfile.objects.create(user=student, iitm_roll_number=f'S2-{number}', level='DEGREE',
            courses=['Python'], cgpa='8.0', approval_status='APPROVED')
        return student

    def request_payload(self):
        return {'pathway': 'JOB', 'domain': 'Software',
                'problem_statement': 'I need structured backend career guidance and a concrete interview preparation plan.'}

    def new_request_and_check(self, number):
        student = self.new_student(number)
        sent = self.call(student, 'post', 'requests/', self.request_payload())
        self.assertEqual(sent.status_code, 201, sent.data)
        check = self.call(self.admin, 'post', f'admin/requests/{sent.data["id"]}/availability/',
                          {'mentor_id': self.mentor.pk})
        return student, sent, check

    def new_mentor(self, number):
        mentor = User.objects.create_user(f'sprint2-mentor-{number}@example.org', 'GoodPass123!', role='MENTOR')
        MentorProfile.objects.create(user=mentor, alumni_roll_number=f'S2-M{number}', graduation_year=2022,
            domain='Software', specialty='Backend', current_role='Engineer', is_verified=True)
        return mentor

    def test_01_active_relationship_visible_to_participants(self):
        for user in (self.student, self.mentor):
            with self.subTest(role=user.role):
                r = self.call(user, 'get', f'mentorships/{self.pair.pk}/')
                self.assertEqual(r.status_code, 200, r.data)
                self.assertEqual(r.data['status'], 'ACTIVE')

    def test_02_pause_active_relationship(self):
        r = self.call(self.admin, 'post', f'admin/mentorships/{self.pair.pk}/pause/', {'reason': 'Temporary break'})
        self.assertEqual(r.status_code, 200, getattr(r, 'data', r.content.decode()))
        self.pair.refresh_from_db()
        self.assertEqual(self.pair.status, 'PAUSED')

    def test_03_close_requires_reason_and_blocks_repeat(self):
        path = f'admin/mentorships/{self.pair.pk}/close/'
        self.assertEqual(self.call(self.admin, 'post', path, {}).status_code, 400)
        r = self.call(self.admin, 'post', path, {'reason': 'Goals achieved'})
        self.assertEqual(r.status_code, 200, r.data)
        self.pair.refresh_from_db()
        self.assertEqual(self.pair.status, 'CLOSED')
        self.assertEqual(self.call(self.admin, 'post', path, {'reason': 'Again'}).status_code, 400)

    def test_04_student_cannot_change_relationship_state(self):
        r = self.call(self.student, 'post', f'admin/mentorships/{self.pair.pk}/close/', {'reason': 'No permission'})
        self.assertEqual(r.status_code, 403)
        self.pair.refresh_from_db()
        self.assertEqual(self.pair.status, 'ACTIVE')

    def test_05_schedule_future_session_without_marking_held(self):
        day = (timezone.localdate() + timedelta(days=2)).isoformat()
        r = self.call(self.student, 'post', f'mentorships/{self.pair.pk}/meetings/schedule/',
                      {'session_date': day, 'duration_minutes': 60})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['status'], 'SCHEDULED')
        self.assertEqual(str(r.data['session_date']), day)

    def test_06_reject_past_session_scheduling(self):
        day = (timezone.localdate() - timedelta(days=1)).isoformat()
        r = self.call(self.student, 'post', f'mentorships/{self.pair.pk}/meetings/schedule/',
                      {'session_date': day, 'duration_minutes': 60})
        self.assertEqual(r.status_code, 400, r.data)
        self.assertFalse(Meeting.objects.filter(mentorship=self.pair).exists())

    def test_07_reschedule_future_session(self):
        day = (timezone.localdate() + timedelta(days=2)).isoformat()
        later = (timezone.localdate() + timedelta(days=3)).isoformat()
        meeting = Meeting.objects.create(mentorship=self.pair, session_date=day,
            duration_minutes=60, logged_by=self.student)
        r = self.call(self.student, 'post', f'meetings/{meeting.pk}/reschedule/', {'session_date': later})
        self.assertEqual(r.status_code, 200, r.data)
        meeting.refresh_from_db()
        self.assertEqual(meeting.session_date.isoformat(), later)

    def test_08_reject_overlapping_mentor_sessions(self):
        day = (timezone.localdate() + timedelta(days=2)).isoformat()
        first = self.call(self.mentor, 'post', f'mentorships/{self.pair.pk}/meetings/schedule/',
                          {'session_date': day, 'start_time': '10:00', 'duration_minutes': 60})
        self.assertEqual(first.status_code, 201, first.data)
        second = self.call(self.student, 'post', f'mentorships/{self.pair.pk}/meetings/schedule/',
                           {'session_date': day, 'start_time': '10:30', 'duration_minutes': 60})
        self.assertEqual(second.status_code, 400, second.data)
        self.assertEqual(Meeting.objects.filter(mentorship=self.pair).count(), 1)

    def test_09_session_notes_are_saved_and_returned(self):
        r = self.call(self.mentor, 'post', f'mentorships/{self.pair.pk}/meetings/',
            {'session_date': timezone.localdate().isoformat(), 'duration_minutes': 30,
             'notes': 'Reviewed portfolio and agreed next steps.'})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['notes'], 'Reviewed portfolio and agreed next steps.')

    def test_10_feedback_rejected_before_completed_session(self):
        r = self.call(self.student, 'post', f'mentorships/{self.pair.pk}/feedback/',
                      {'kind': 'GENERAL', 'text': 'Helpful advice', 'rating': 5})
        self.assertEqual(r.status_code, 400, r.data)
        self.assertFalse(Feedback.objects.filter(mentorship=self.pair).exists())

    def test_11_rating_accepted_after_completed_session(self):
        Meeting.objects.create(mentorship=self.pair, session_date=timezone.localdate(),
            duration_minutes=30, status='HELD', logged_by=self.mentor, mentor_confirmed=True)
        r = self.call(self.student, 'post', f'mentorships/{self.pair.pk}/feedback/',
                      {'kind': 'GENERAL', 'text': 'Helpful advice', 'rating': 5})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['rating'], 5)
        self.assertEqual(Feedback.objects.get(pk=r.data['id']).rating, 5)

    def test_12_reject_invalid_rating_after_completed_session(self):
        Meeting.objects.create(mentorship=self.pair, session_date=timezone.localdate(),
            duration_minutes=30, status='HELD', logged_by=self.mentor, mentor_confirmed=True)
        for rating in (0, 6):
            with self.subTest(rating=rating):
                r = self.call(self.student, 'post', f'mentorships/{self.pair.pk}/feedback/',
                    {'kind': 'GENERAL', 'text': 'Helpful advice', 'rating': rating})
                self.assertEqual(r.status_code, 400, r.data)

    def test_13_student_sends_pending_request(self):
        student = self.new_student(13)
        r = self.call(student, 'post', 'requests/', self.request_payload())
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['status'], 'SUBMITTED')

    def test_14_duplicate_open_request_rejected(self):
        student = self.new_student(14)
        self.assertEqual(self.call(student, 'post', 'requests/', self.request_payload()).status_code, 201)
        r = self.call(student, 'post', 'requests/', self.request_payload())
        self.assertEqual(r.status_code, 400, r.data)
        self.assertEqual(MentoringRequest.objects.filter(student=student).count(), 1)

    def test_15_student_withdraws_pending_request_once(self):
        student = self.new_student(15)
        created = self.call(student, 'post', 'requests/', self.request_payload())
        path = f'requests/{created.data["id"]}/withdraw/'
        self.assertEqual(self.call(student, 'post', path).data['status'], 'WITHDRAWN')
        self.assertEqual(self.call(student, 'post', path).status_code, 400)

    def test_16_only_owner_student_can_withdraw(self):
        student = self.new_student(16)
        created = self.call(student, 'post', 'requests/', self.request_payload())
        path = f'requests/{created.data["id"]}/withdraw/'
        self.assertIn(self.call(self.student, 'post', path).status_code, (403, 404))
        self.assertIn(self.call(self.mentor, 'post', path).status_code, (403, 404))
        self.assertEqual(MentoringRequest.objects.get(pk=created.data['id']).status, 'SUBMITTED')

    def test_17_only_assigned_mentor_accepts_or_rejects(self):
        student = self.new_student(17)
        request = self.call(student, 'post', 'requests/', self.request_payload())
        mentor = self.new_mentor(17)
        check = self.call(self.admin, 'post', f'admin/requests/{request.data["id"]}/availability/', {'mentor_id': mentor.pk})
        self.assertEqual(check.status_code, 201, check.data)
        path = f'availability/{check.data["id"]}/respond/'
        self.assertEqual(self.call(student, 'post', path, {'decision': 'CONFIRMED'}).status_code, 403)
        self.assertEqual(self.call(self.mentor, 'post', path, {'decision': 'CONFIRMED'}).status_code, 403)
        accepted = self.call(mentor, 'post', path, {'decision': 'CONFIRMED'})
        self.assertEqual(accepted.status_code, 200, accepted.data)
        self.assertEqual(accepted.data['status'], 'CONFIRMED')
        self.assertTrue(AuditLog.objects.filter(action='AVAILABILITY_CONFIRMED', entity_id=check.data['id']).exists())

    def test_18_invalid_and_repeat_mentor_decisions_rejected(self):
        student = self.new_student(18)
        request = self.call(student, 'post', 'requests/', self.request_payload())
        mentor = self.new_mentor(18)
        check = self.call(self.admin, 'post', f'admin/requests/{request.data["id"]}/availability/', {'mentor_id': mentor.pk})
        self.assertEqual(check.status_code, 201, check.data)
        path = f'availability/{check.data["id"]}/respond/'
        self.assertEqual(self.call(mentor, 'post', path, {'decision': 'INVALID'}).status_code, 400)
        rejected = self.call(mentor, 'post', path, {'decision': 'DECLINED'})
        self.assertEqual(rejected.status_code, 200, rejected.data)
        self.assertEqual(rejected.data['status'], 'DECLINED')
        self.assertTrue(AuditLog.objects.filter(action='AVAILABILITY_DECLINED', entity_id=check.data['id']).exists())
        self.assertEqual(self.call(mentor, 'post', path, {'decision': 'CONFIRMED'}).status_code, 400)

    def test_19_full_capacity_mentor_cannot_receive_request(self):
        _, sent, check = self.new_request_and_check(19)
        self.assertEqual(check.status_code, 400, getattr(check, 'data', None))
        self.assertFalse(AvailabilityCheck.objects.filter(request_id=sent.data['id']).exists())

    def test_20_request_creates_audit_entry(self):
        student = self.new_student(20)
        created = self.call(student, 'post', 'requests/', self.request_payload())
        self.assertEqual(created.status_code, 201, created.data)
        self.assertTrue(AuditLog.objects.filter(action='REQUEST_CREATED', entity_id=created.data['id']).exists())

    def test_21_withdrawal_creates_status_audit_entry(self):
        student = self.new_student(21)
        created = self.call(student, 'post', 'requests/', self.request_payload())
        self.call(student, 'post', f'requests/{created.data["id"]}/withdraw/')
        self.assertTrue(AuditLog.objects.filter(action='REQUEST_WITHDRAWN', entity_id=created.data['id']).exists())

    def test_22_notifications_mark_read_and_are_private(self):
        note = Notification.objects.create(recipient=self.student, title='Request update', message='Status changed')
        path = f'notifications/{note.pk}/read/'
        self.assertEqual(self.call(self.mentor, 'post', path).status_code, 404)
        self.assertFalse(Notification.objects.get(pk=note.pk).is_read)
        r = self.call(self.student, 'post', path)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(Notification.objects.get(pk=note.pk).is_read)

    def test_23_admin_only_audit_query(self):
        self.assertEqual(self.call(self.student, 'get', 'admin/audit/').status_code, 403)
        self.assertEqual(self.call(self.mentor, 'get', 'admin/audit/').status_code, 403)
        r = self.call(self.admin, 'get', 'admin/audit/')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn('results', r.data)

    def test_24_admin_insights_aggregate_only(self):
        self.assertEqual(self.call(self.student, 'get', 'admin/insights/').status_code, 403)
        r = self.call(self.admin, 'get', 'admin/insights/')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data['aggregate_only'])
        self.assertNotIn(self.student.email, str(r.data))

    def test_25_dropoff_flags_admin_only_and_advisory(self):
        self.assertEqual(self.call(self.student, 'get', 'admin/insights/at-risk/').status_code, 403)
        r = self.call(self.admin, 'get', 'admin/insights/at-risk/?min_level=LOW')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data['advisory_only'])
        self.assertFalse(r.data['status_changed'])
        self.assertEqual(self.pair.status, 'ACTIVE')

    def test_26_summary_draft_can_be_discarded(self):
        meeting = Meeting.objects.create(mentorship=self.pair, session_date=timezone.localdate(),
            duration_minutes=30, logged_by=self.mentor)
        path = f'mentorships/{self.pair.pk}/meetings/{meeting.pk}/summary/'
        with mock.patch('apps.assistant_ai.llm.generate_detailed', return_value=LLMResult(None, 'mock', 'unavailable')):
            r = self.call(self.mentor, 'post', path, {'notes': 'We reviewed the portfolio and agreed on next steps.'})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(r.data['stored'])
        self.assertTrue(r.data['review_required'])
        self.assertFalse(MeetingSummary.objects.filter(meeting=meeting).exists())

    def test_27_edited_summary_saved_only_after_confirmation(self):
        meeting = Meeting.objects.create(mentorship=self.pair, session_date=timezone.localdate(),
            duration_minutes=30, logged_by=self.mentor)
        path = f'mentorships/{self.pair.pk}/meetings/{meeting.pk}/summary/confirm/'
        with override_settings(SANGAM_STORE_AI_SUMMARIES=True):
            r = self.call(self.mentor, 'post', path, {'summary': 'Edited by mentor.', 'action_items': ['Prepare CV']})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(MeetingSummary.objects.get(meeting=meeting).summary, 'Edited by mentor.')

    def test_28_llm_timeout_returns_fallback_without_saving(self):
        meeting = Meeting.objects.create(mentorship=self.pair, session_date=timezone.localdate(),
            duration_minutes=30, logged_by=self.mentor)
        path = f'mentorships/{self.pair.pk}/meetings/{meeting.pk}/summary/'
        with mock.patch('apps.assistant_ai.llm.generate_detailed', return_value=LLMResult(None, 'mock', 'timeout')):
            r = self.call(self.mentor, 'post', path, {'notes': 'We reviewed the portfolio and agreed on next steps.'})
        self.assertEqual(r.status_code, 503, r.data)
        self.assertTrue(r.data['fallback'])
        self.assertTrue(r.data['summary'])
        self.assertFalse(MeetingSummary.objects.filter(meeting=meeting).exists())

    def test_29_pii_removed_before_model_call(self):
        meeting = Meeting.objects.create(mentorship=self.pair, session_date=timezone.localdate(),
            duration_minutes=30, logged_by=self.mentor)
        path = f'mentorships/{self.pair.pk}/meetings/{meeting.pk}/summary/'
        prompts = []
        def fake_llm(prompt, **kwargs):
            prompts.append(prompt)
            return LLMResult(None, 'mock', 'unavailable')
        with mock.patch('apps.assistant_ai.llm.generate_detailed', side_effect=fake_llm):
            r = self.call(self.mentor, 'post', path, {'notes': 'Email asha@example.com or call +91 9876543210 about the portfolio.'})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(prompts)
        self.assertNotIn('asha@example.com', str(prompts))
        self.assertNotIn('9876543210', str(prompts))

    def test_30_request_triggers_student_notification(self):
        student = self.new_student(30)
        created = self.call(student, 'post', 'requests/', self.request_payload())
        self.assertEqual(created.status_code, 201, created.data)
        self.assertTrue(Notification.objects.filter(recipient=student).exists())

    def test_31_acceptance_triggers_student_notification(self):
        student = self.new_student(31)
        request = self.call(student, 'post', 'requests/', self.request_payload())
        mentor = self.new_mentor(31)
        check = self.call(self.admin, 'post', f'admin/requests/{request.data["id"]}/availability/', {'mentor_id': mentor.pk})
        self.assertEqual(check.status_code, 201, check.data)
        before = Notification.objects.filter(recipient=student).count()
        response = self.call(mentor, 'post', f'availability/{check.data["id"]}/respond/', {'decision': 'CONFIRMED'})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertGreater(Notification.objects.filter(recipient=student).count(), before)

    def test_32_upcoming_session_triggers_notification(self):
        day = (timezone.localdate() + timedelta(days=2)).isoformat()
        before = Notification.objects.filter(recipient=self.mentor).count()
        created = self.call(self.student, 'post', f'mentorships/{self.pair.pk}/meetings/schedule/',
                            {'session_date': day, 'duration_minutes': 60})
        self.assertEqual(created.status_code, 201, created.data)
        self.assertGreater(Notification.objects.filter(recipient=self.mentor).count(), before)
