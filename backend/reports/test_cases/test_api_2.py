"""Fifteen independent accounts API contracts for the second report set."""
from urllib.parse import parse_qs, urlparse

from django.core import mail
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.accounts.models import MentorProfile, StudentProfile, User


def case(title, inputs, expected):
    """Attach report descriptions without changing test execution."""
    def decorate(method):
        return method
    return decorate


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AccountsAPISet2Tests(APITestCase):
    password = 'Orchid!River4729'

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin2@iitm.ac.in', cls.password, role='ADMIN', is_staff=True)
        cls.student = User.objects.create_user('student2@iitm.ac.in', cls.password, role='STUDENT')
        cls.profile = StudentProfile.objects.create(
            user=cls.student, iitm_roll_number='23F200001', level='DEGREE',
            courses=['Databases'], cgpa='8.50', approval_status='APPROVED')
        cls.mentor = User.objects.create_user('mentor2@example.com', role='MENTOR', first_name='Alumni')
        cls.mentor_profile = MentorProfile.objects.create(
            user=cls.mentor, alumni_roll_number='19F200001', graduation_year=2023,
            domain='Software', specialty='Backend', current_role='Engineer',
            career_path='Engineering', skills=['Python'], is_verified=True,
            is_discoverable=True, is_available=True)

    def request(self, method, path, data=None, user=None):
        self.client.force_authenticate(user=user)
        return getattr(self.client, method)('/api/v1/' + path, data=data, format='json')

    def invitation(self):
        response = self.request('post', f'admin/mentors/{self.mentor.pk}/invite/', {}, self.admin)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('token', response.data)
        self.assertEqual(mail.outbox[-1].to, [self.mentor.email])
        link = mail.outbox[-1].body.split('Activate your account: ', 1)[1].strip()
        return {k: v[0] for k, v in parse_qs(urlparse(link).query).items()}

    @case('Activate an invited mentor',
          'Admin sends invitation; anonymous POST auth/mentor/activate/ with emailed uid/token and a strong password; log in.',
          'Invitation HTTP 200 without token disclosure; activation HTTP 200/activated=true; stored password verifies; login HTTP 200 with access token.')
    def test_invited_mentor_activates_and_logs_in(self):
        response = self.request('post', 'auth/mentor/activate/', dict(self.invitation(), password=self.password))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'activated': True})
        self.mentor.refresh_from_db()
        self.assertTrue(self.mentor.check_password(self.password))
        login = self.request('post', 'auth/token/', {'email': self.mentor.email, 'password': self.password})
        self.assertEqual(login.status_code, 200)
        self.assertIn('access', login.data)

    @case('Reject a tampered activation token',
          'POST auth/mentor/activate/ with valid invitation uid, modified token and strong password.',
          'HTTP 400; mentor password remains unusable.')
    def test_activation_rejects_tampered_token(self):
        payload = dict(self.invitation(), password=self.password)
        payload['token'] += 'tampered'
        self.assertEqual(self.request('post', 'auth/mentor/activate/', payload).status_code, 400)
        self.mentor.refresh_from_db()
        self.assertFalse(self.mentor.has_usable_password())

    @case('Prevent activation token replay',
          'Activate once with a valid invitation; reuse the same uid/token with a different strong password.',
          'First HTTP 200; replay HTTP 400; original password still verifies and replacement does not.')
    def test_activation_token_cannot_be_replayed(self):
        payload = dict(self.invitation(), password=self.password)
        self.assertEqual(self.request('post', 'auth/mentor/activate/', payload).status_code, 200)
        payload['password'] = 'Different!River7842'
        self.assertEqual(self.request('post', 'auth/mentor/activate/', payload).status_code, 400)
        self.mentor.refresh_from_db()
        self.assertTrue(self.mentor.check_password(self.password))
        self.assertFalse(self.mentor.check_password(payload['password']))

    @case('Toggle mentor availability',
          'Verified mentor PATCH mentor/availability/ with false then true.',
          'Both HTTP 200; response and database is_available match each requested boolean.')
    def test_verified_mentor_toggles_availability(self):
        for value in (False, True):
            with self.subTest(value=value):
                response = self.request('patch', 'mentor/availability/', {'is_available': value}, self.mentor)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data, {'is_available': value})
                self.mentor_profile.refresh_from_db()
                self.assertEqual(self.mentor_profile.is_available, value)

    @case('Reject nonboolean availability',
          'Verified mentor PATCH mentor/availability/ with string false, integer 0, null, and missing value.',
          'All four HTTP 400; availability remains true.')
    def test_availability_requires_json_boolean(self):
        for payload in ({'is_available': 'false'}, {'is_available': 0}, {'is_available': None}, {}):
            with self.subTest(payload=payload):
                self.assertEqual(self.request('patch', 'mentor/availability/', payload, self.mentor).status_code, 400)
                self.mentor_profile.refresh_from_db()
                self.assertTrue(self.mentor_profile.is_available)

    @case('Deny unverified mentor availability changes',
          'Mark mentor unverified; PATCH mentor/availability/ with false.',
          'HTTP 403; stored availability remains true.')
    def test_unverified_mentor_cannot_change_availability(self):
        self.mentor_profile.is_verified = False
        self.mentor_profile.save()
        self.assertEqual(self.request('patch', 'mentor/availability/', {'is_available': False}, self.mentor).status_code, 403)
        self.mentor_profile.refresh_from_db()
        self.assertTrue(self.mentor_profile.is_available)

    @case('Update own professional profile',
          'Mentor PATCH mentor/profile/ with company, bio and skills; GET mentor/profile/.',
          'Both HTTP 200; all three fields persisted and returned; profile belongs to current mentor.')
    def test_mentor_updates_professional_profile(self):
        payload = {'company': 'Example Labs', 'bio': 'Backend mentor', 'skills': ['Python', 'SQL']}
        self.assertEqual(self.request('patch', 'mentor/profile/', payload, self.mentor).status_code, 200)
        response = self.request('get', 'mentor/profile/', user=self.mentor)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user'], self.mentor.pk)
        self.mentor_profile.refresh_from_db()
        for field, value in payload.items():
            self.assertEqual(getattr(self.mentor_profile, field), value)
            self.assertEqual(response.data[field], value)

    @case('Protect mentor administrative fields',
          'Unverified mentor PATCH mentor/profile/ attempting to change verification, discoverability and alumni roll number.',
          'HTTP 200 with unsupported fields ignored; verification stays false, discoverability true, alumni roll number unchanged.')
    def test_mentor_cannot_edit_administrative_fields(self):
        self.mentor_profile.is_verified = False
        self.mentor_profile.save()
        payload = {'is_verified': True, 'is_discoverable': False, 'alumni_roll_number': 'FORGED'}
        self.assertEqual(self.request('patch', 'mentor/profile/', payload, self.mentor).status_code, 200)
        self.mentor_profile.refresh_from_db()
        self.assertFalse(self.mentor_profile.is_verified)
        self.assertTrue(self.mentor_profile.is_discoverable)
        self.assertEqual(self.mentor_profile.alumni_roll_number, '19F200001')

    @case('Validate mentor experience bounds',
          'Mentor PATCH mentor/profile/ with experience_years -1 and 81.',
          'Both HTTP 400 with experience_years error; original experience unchanged.')
    def test_mentor_experience_outside_bounds_is_rejected(self):
        original = self.mentor_profile.experience_years
        for value in (-1, 81):
            with self.subTest(value=value):
                response = self.request('patch', 'mentor/profile/', {'experience_years': value}, self.mentor)
                self.assertEqual(response.status_code, 400)
                self.assertIn('experience_years', response.data)
                self.mentor_profile.refresh_from_db()
                self.assertEqual(self.mentor_profile.experience_years, original)

    @case('Admin hides a mentor from discovery',
          'Admin PATCH admin/mentors/{id}/ with is_discoverable=false; approved student lists mentors.',
          'Update HTTP 200 and false persisted; directory HTTP 200 with zero results.')
    def test_admin_can_hide_mentor_from_directory(self):
        response = self.request('patch', f'admin/mentors/{self.mentor.pk}/', {'is_discoverable': False}, self.admin)
        self.assertEqual(response.status_code, 200)
        self.mentor_profile.refresh_from_db()
        self.assertFalse(self.mentor_profile.is_discoverable)
        directory = self.request('get', 'mentors/', user=self.student)
        self.assertEqual(directory.status_code, 200)
        self.assertEqual(directory.data['count'], 0)

    @case('Restrict pending students from the directory',
          'Set student PENDING; GET mentors/, mentors/facets/, and mentors/{id}/.',
          'All three requests return HTTP 403.')
    def test_pending_student_cannot_browse_directory(self):
        self.profile.approval_status = 'PENDING'
        self.profile.save()
        for path in ('mentors/', 'mentors/facets/', f'mentors/{self.mentor.pk}/'):
            with self.subTest(path=path):
                self.assertEqual(self.request('get', path, user=self.student).status_code, 403)

    @case('Exclude ineligible mentors from discovery',
          'Separately set mentor unverified, undiscoverable, inactive, or role STUDENT; approved student lists directory and opens detail.',
          'Each list HTTP 200/count 0; each detail HTTP 404.')
    def test_directory_excludes_ineligible_mentors(self):
        for obj, field, value in ((self.mentor_profile, 'is_verified', False),
                                  (self.mentor_profile, 'is_discoverable', False),
                                  (self.mentor, 'is_active', False), (self.mentor, 'role', 'STUDENT')):
            with self.subTest(field=field):
                original = getattr(obj, field)
                setattr(obj, field, value)
                obj.save()
                response = self.request('get', 'mentors/', user=self.student)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data['count'], 0)
                self.assertEqual(self.request('get', f'mentors/{self.mentor.pk}/', user=self.student).status_code, 404)
                setattr(obj, field, original)
                obj.save()

    @case('Combine mentor directory filters',
          'Approved student searches Python with domain=software, specialty=back, career_path=engineer and available=true; then requests available=false.',
          'First HTTP 200/count 1 with fixture mentor ID; second HTTP 200/count 0.')
    def test_directory_combines_search_and_filters(self):
        response = self.request('get', 'mentors/?search=Python&domain=software&specialty=back&career_path=engineer&available=true', user=self.student)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], self.mentor.pk)
        response = self.request('get', 'mentors/?available=false', user=self.student)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 0)

    @case('Normalize directory facets',
          'Set skills to Python, padded SQL, duplicate Python and blank; GET mentors/facets/ as approved student.',
          'HTTP 200; exact facets Software, Backend, Engineering and deduplicated trimmed skills [Python, SQL].')
    def test_directory_facets_trim_and_deduplicate_skills(self):
        self.mentor_profile.skills = ['Python', ' SQL ', 'Python', ' ']
        self.mentor_profile.save()
        response = self.request('get', 'mentors/facets/', user=self.student)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'domains': ['Software'], 'specialties': ['Backend'],
                                         'career_paths': ['Engineering'], 'skills': ['Python', 'SQL']})

    @case('Return public mentor detail without private fields',
          'Approved student GET mentors/{id}/ for an eligible available mentor.',
          'HTTP 200; matching user ID; availability/capacity/accepting_requests true and label Available; email, password and alumni roll number omitted.')
    def test_directory_detail_omits_private_fields(self):
        response = self.request('get', f'mentors/{self.mentor.pk}/', user=self.student)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['id'], self.mentor.pk)
        self.assertEqual(response.data['availability'], {'is_available': True, 'has_capacity': True,
                                                        'accepting_requests': True, 'label': 'Available'})
        for field in ('email', 'password', 'alumni_roll_number'):
            self.assertNotIn(field, response.data)
