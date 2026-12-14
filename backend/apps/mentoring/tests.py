from datetime import date, timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from apps.accounts.models import User, StudentProfile, MentorProfile
from .models import MentoringRequest, Mentorship, Feedback, Meeting

class SangamWorkflowTests(TestCase):
    def setUp(self):
        self.student=User.objects.create_user(email='student@study.iitm.ac.in',password='GoodPass123!',role='STUDENT')
        StudentProfile.objects.create(user=self.student,iitm_roll_number='SAMPLE',level='DEGREE',courses=['Python'],cgpa='8.0',approval_status='APPROVED')
        self.mentor=User.objects.create_user(email='alumni@example.org',password='GoodPass123!',role='MENTOR')
        MentorProfile.objects.create(user=self.mentor,alumni_roll_number='AL1',graduation_year=2022,
            domain='Data & ML',specialty='Machine learning',current_role='Data scientist',experience_years=3,is_verified=True)
        self.iic=User.objects.create_superuser(email='iic@example.org',password='GoodPass123!')
        self.client=APIClient()
        self.data={'pathway':'JOB','domain':'Data & ML','background':'ML student',
            'problem_statement':'I want structured guidance on project portfolio development and preparing for technical data science interviews with specific measurable milestones.'}

    def test_student_request_and_one_open_limit(self):
        self.client.force_authenticate(user=self.student)
        first=self.client.post('/api/v1/requests/',self.data,format='json')
        self.assertEqual(first.status_code,201,first.data)
        self.assertEqual(self.client.post('/api/v1/requests/',self.data,format='json').status_code,400)

    def test_only_iic_can_recommend_and_approve(self):
        r=MentoringRequest.objects.create(student=self.student,**self.data)
        self.client.force_authenticate(user=self.student)
        self.assertEqual(self.client.get(f'/api/v1/admin/requests/{r.pk}/suggestions/').status_code,403)
        self.client.force_authenticate(user=self.iic)
        suggestions=self.client.get(f'/api/v1/admin/requests/{r.pk}/suggestions/')
        self.assertEqual(suggestions.status_code,200,suggestions.data)
        self.assertEqual(suggestions.data['candidates'][0]['mentor_id'],self.mentor.pk)
        check_response=self.client.post(f'/api/v1/admin/requests/{r.pk}/availability/',{'mentor_id':self.mentor.pk},format='json')
        self.assertEqual(check_response.status_code,201,check_response.data)
        check_id=check_response.data['id']
        self.assertEqual(self.client.post(f'/api/v1/admin/availability/{check_id}/approve/').status_code,400)
        self.client.force_authenticate(user=self.mentor)
        response=self.client.post(f'/api/v1/availability/{check_id}/respond/',{'decision':'CONFIRMED'},format='json')
        self.assertEqual(response.status_code,200,response.data)
        self.client.force_authenticate(user=self.iic)
        approved=self.client.post(f'/api/v1/admin/availability/{check_id}/approve/')
        self.assertEqual(approved.status_code,201,approved.data)
        self.assertEqual(Mentorship.objects.filter(status='ACTIVE').count(),1)
        self.assertEqual(self.client.post(f'/api/v1/admin/availability/{check_id}/approve/').status_code,400)

    def test_private_feedback_and_no_chat_field(self):
        r=MentoringRequest.objects.create(student=self.student,**self.data)
        from .models import AvailabilityCheck
        check=AvailabilityCheck.objects.create(request=r,mentor=self.mentor,status='USED')
        pair=Mentorship.objects.create(request=r,availability_check=check,student=self.student,mentor=self.mentor,approved_by=self.iic)
        Feedback.objects.create(mentorship=pair,author=self.student,kind='GENERAL',text='Private IIC note')
        self.client.force_authenticate(user=self.mentor)
        response=self.client.get(f'/api/v1/mentorships/{pair.pk}/feedback/')
        self.assertEqual(response.status_code,200)
        self.assertEqual(len(response.data),0)
        self.assertNotIn('conversation', [field.name for field in Meeting._meta.fields])
        self.assertNotIn('rating', [field.name for field in Feedback._meta.fields])

    def test_mentor_does_not_see_student_contact_before_iic_approval(self):
        r=MentoringRequest.objects.create(student=self.student,**self.data)
        self.client.force_authenticate(user=self.iic)
        c=self.client.post(f'/api/v1/admin/requests/{r.pk}/availability/',{'mentor_id':self.mentor.pk},format='json')
        self.assertEqual(c.status_code,201)
        self.client.force_authenticate(user=self.mentor)
        response=self.client.get(f'/api/v1/availability/{c.data["id"]}/')
        self.assertEqual(response.status_code,200)
        self.assertNotIn('email',str(response.data).lower())

    def test_chatbot_rate_and_no_db_transcript(self):
        from apps.assistant_ai.models import KnowledgeArticle
        KnowledgeArticle.objects.create(title='Requesting a mentor',content='Submit a pathway, domain and specific question.',is_published=True)
        self.client.force_authenticate(user=self.student)
        response=self.client.post('/api/v1/ai/chat/',{'message':'How do I request a mentor?'},format='json')
        self.assertEqual(response.status_code,200,response.data)
        self.assertFalse(response.data['message_stored'])


class ValidationAndFrontendFixesTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(email='student2@study.iitm.ac.in', password='GoodPass123!', role='STUDENT', first_name='Asha', last_name='Rao')
        StudentProfile.objects.create(user=self.student, iitm_roll_number='21f100999', level='DEGREE', courses=['Python'], cgpa='8.4', approval_status='APPROVED')
        self.mentor = User.objects.create_user(email='mentor2@example.org', password='GoodPass123!', role='MENTOR', first_name='Vikram', last_name='Nair')
        MentorProfile.objects.create(user=self.mentor, alumni_roll_number='AL99', graduation_year=2022,
                                     domain='Software', specialty='Backend', current_role='Engineer', experience_years=4, is_verified=True)
        self.iic = User.objects.create_superuser(email='iic2@example.org', password='GoodPass123!', first_name='Kavita', last_name='Iyer')
        self.client = APIClient()
        self.req_data = {
            'pathway': 'JOB',
            'domain': 'Software',
            'background': 'Degree student',
            'problem_statement': 'Looking for detailed backend engineering guidance, database schema optimization, and mock interview practice.',
        }

    def test_edit_own_name_and_validation(self):
        self.client.force_authenticate(user=self.student)
        self.assertEqual(self.client.patch('/api/v1/auth/me/', {'first_name': '   ', 'last_name': 'Verma'}, format='json').status_code, 400)
        res = self.client.patch('/api/v1/auth/me/', {'first_name': 'Ananya', 'last_name': 'Verma'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['first_name'], 'Ananya')
        self.assertEqual(res.data['last_name'], 'Verma')
        self.student.refresh_from_db()
        self.assertEqual(self.student.get_full_name(), 'Ananya Verma')

    def test_request_status_validation_on_transition(self):
        req = MentoringRequest.objects.create(student=self.student, **self.req_data)
        self.client.force_authenticate(user=self.iic)
        self.assertEqual(self.client.post(f'/api/v1/admin/requests/{req.pk}/transition/', {'to_status': 'INVALID'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(f'/api/v1/admin/requests/{req.pk}/transition/', {'to_status': 'MATCHED'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(f'/api/v1/admin/requests/{req.pk}/transition/', {'to_status': 'CLOSED'}, format='json').status_code, 400)
        ok = self.client.post(f'/api/v1/admin/requests/{req.pk}/transition/', {'to_status': 'UNDER_REVIEW'}, format='json')
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data['status'], 'UNDER_REVIEW')
        closed = self.client.post(f'/api/v1/admin/requests/{req.pk}/transition/', {'to_status': 'CLOSED', 'note': 'Resolved offline'}, format='json')
        self.assertEqual(closed.status_code, 200)
        self.assertEqual(closed.data['status'], 'CLOSED')
        self.assertEqual(self.client.post(f'/api/v1/admin/requests/{req.pk}/transition/', {'to_status': 'WAITING'}, format='json').status_code, 400)

    def test_meeting_length_validation_and_reassignment(self):
        from .models import AvailabilityCheck
        req = MentoringRequest.objects.create(student=self.student, **self.req_data, status='MATCHED')
        chk = AvailabilityCheck.objects.create(request=req, mentor=self.mentor, status='USED')
        pair = Mentorship.objects.create(request=req, availability_check=chk, student=self.student, mentor=self.mentor, approved_by=self.iic)

        self.client.force_authenticate(user=self.mentor)
        self.assertEqual(self.client.post(f'/api/v1/mentorships/{pair.pk}/meetings/schedule/', {'duration_minutes': 0}, format='json').status_code, 400)
        self.assertEqual(self.client.post(f'/api/v1/mentorships/{pair.pk}/meetings/schedule/', {'duration_minutes': 721}, format='json').status_code, 400)
        self.assertEqual(self.client.post(f'/api/v1/mentorships/{pair.pk}/meetings/schedule/', {'duration_minutes': 'abc'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(f'/api/v1/mentorships/{pair.pk}/meetings/schedule/', {'date': today_str(), 'start_time': '18:30', 'end_time': '18:00'}, format='json').status_code, 400)

        created = self.client.post(f'/api/v1/mentorships/{pair.pk}/meetings/schedule/', {'date': today_str(), 'start_time': '18:30', 'end_time': '19:15'}, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data['duration_minutes'], 45)
        mid = created.data['id']
        self.assertEqual(self.client.post(f'/api/v1/meetings/{mid}/reschedule/', {'duration_minutes': 900}, format='json').status_code, 400)
        moved = self.client.post(f'/api/v1/meetings/{mid}/reschedule/', {'duration_minutes': 60}, format='json')
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.data['duration_minutes'], 60)

        self.client.force_authenticate(user=self.iic)
        self.assertEqual(self.client.post(f'/api/v1/admin/mentorships/{pair.pk}/reassign/', {'reason': '  '}, format='json').status_code, 400)
        reassigned = self.client.post(f'/api/v1/admin/mentorships/{pair.pk}/reassign/', {'reason': 'Domain shift requested'}, format='json')
        self.assertEqual(reassigned.status_code, 200, reassigned.data)
        self.assertEqual(reassigned.data['status'], 'WAITING')
        pair.refresh_from_db()
        self.assertEqual(pair.status, 'CLOSED')
        self.assertEqual(self.client.post(f'/api/v1/admin/mentorships/{pair.pk}/reassign/', {'reason': 'Again'}, format='json').status_code, 400)

    def test_help_article_validation(self):
        self.client.force_authenticate(user=self.iic)
        self.assertEqual(self.client.post('/api/v1/admin/knowledge/', {'title': '   ', 'content': 'Body'}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/v1/admin/knowledge/', {'title': 'Valid', 'content': ''}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/v1/admin/knowledge/', {'title': 'Valid', 'content': 'Body', 'audience': 'PUBLIC'}, format='json').status_code, 400)
        created = self.client.post('/api/v1/admin/knowledge/', {'title': 'Valid Guide', 'content': 'Clear institutional instructions.', 'audience': 'STUDENT', 'is_published': True}, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        aid = created.data['id']
        self.assertEqual(self.client.patch(f'/api/v1/admin/knowledge/{aid}/', {'title': ''}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(f'/api/v1/admin/knowledge/{aid}/', {'audience': 'INVALID'}, format='json').status_code, 400)
        updated = self.client.patch(f'/api/v1/admin/knowledge/{aid}/', {'title': 'Updated Guide'}, format='json')
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data['title'], 'Updated Guide')

    def test_goal_update_and_delete_permissions_and_validation(self):
        from .models import AvailabilityCheck
        req = MentoringRequest.objects.create(student=self.student, **self.req_data, status='MATCHED')
        chk = AvailabilityCheck.objects.create(request=req, mentor=self.mentor, status='USED')
        pair = Mentorship.objects.create(request=req, availability_check=chk, student=self.student, mentor=self.mentor, approved_by=self.iic)

        self.client.force_authenticate(user=self.student)
        g = self.client.post(f'/api/v1/mentorships/{pair.pk}/goals/', {'slot': 1, 'title': 'Initial goal', 'target_date': today_str()}, format='json')
        self.assertEqual(g.status_code, 201, g.data)
        gid = g.data['id']

        self.assertEqual(self.client.patch(f'/api/v1/goals/{gid}/', {'title': '   '}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(f'/api/v1/goals/{gid}/', {'target_date': 'not-a-date'}, format='json').status_code, 400)
        edited = self.client.patch(f'/api/v1/goals/{gid}/', {'title': 'Refined SQL goal', 'target_date': '2027-01-15'}, format='json')
        self.assertEqual(edited.status_code, 200, edited.data)
        self.assertEqual(edited.data['title'], 'Refined SQL goal')
        self.assertEqual(edited.data['target_date'], '2027-01-15')

        self.client.force_authenticate(user=self.iic)
        self.assertEqual(self.client.patch(f'/api/v1/goals/{gid}/', {'title': 'Admin edit'}, format='json').status_code, 403)

        self.client.force_authenticate(user=self.mentor)
        deleted = self.client.delete(f'/api/v1/goals/{gid}/')
        self.assertEqual(deleted.status_code, 204)

    def test_requests_comma_separated_status_and_search_filter(self):
        self.client.force_authenticate(user=self.student)
        res = self.client.post(
            '/api/v1/requests/',
            {
                'pathway': 'JOB',
                'domain': 'Software',
                'background': 'Final term student',
                'problem_statement': 'Preparing for backend systems interviews and need structured review of distributed API projects and SQL tuning.',
            },
            format='json',
        )
        self.assertEqual(res.status_code, 201, res.data)

        self.client.force_authenticate(user=self.iic)
        open_list = self.client.get('/api/v1/requests/?status=SUBMITTED,UNDER_REVIEW,WAITING')
        self.assertEqual(open_list.status_code, 200)
        self.assertEqual(open_list.data['count'], 1)

        searched = self.client.get('/api/v1/requests/?status=SUBMITTED,UNDER_REVIEW,WAITING&search=backend')
        self.assertEqual(searched.status_code, 200)
        self.assertEqual(searched.data['count'], 1)


def today_str():
    return timezone.localdate().isoformat()
