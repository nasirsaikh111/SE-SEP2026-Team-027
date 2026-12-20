"""Seed script for an established, long-running Sangam deployment.

Populates a realistic 6-month institutional dataset with authentic Indian names:
- 2 IIC Administrators
- 20 Alumni Mentors (18 verified across Data & ML, Software, Analytics, Product, Higher Studies; 2 pending verification)
- 24 IITM BS Students (20 approved, 3 pending review, 1 rejected with feedback)
- 9 Historical Completed (CLOSED) Mentorships across the past 6 months with goals, confirmed meetings, feedback, and outcomes
- 6 Active Mentorships in progress (including one triggering inactivity/feedback alerts)
- Open Request Queue: 2 confirmed matches awaiting IIC approval, 2 awaiting mentor reply, 2 declined/waiting, 4 awaiting IIC review, 2 withdrawn
- Open & Resolved Alerts, AI Priority Assessments, Knowledge Base Articles, Notifications, and Audit Log history
"""
from datetime import date, datetime, time, timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import User, StudentProfile, MentorProfile
from apps.assistant_ai.models import KnowledgeArticle, AIRequestAssessment, MatchSuggestionAudit
from apps.assistant_ai.services import assess_request_priority
from apps.mentoring import services
from apps.mentoring.models import (
    MentoringRequest, AvailabilityCheck, Mentorship, Goal, Meeting,
    Feedback, Outcome, Notification, AuditLog, Alert,
)

PASSWORD = 'SangamDemo!2026'


def make_dt(day: date, hour: int = 11, minute: int = 0):
    naive = datetime.combine(day, time(hour, minute))
    return timezone.make_aware(naive, timezone.get_current_timezone())


def set_created_at(model, pk, dt):
    model.objects.filter(pk=pk).update(created_at=dt)


MENTORS = [
    # Verified & discoverable
    ('arjun.k@alumni.example.org', 'Arjun', 'Kulkarni', '19F100112', 2023, 'Data & ML',
     'Machine learning engineering & MLOps', 'Senior Data Scientist', 'Fractal Analytics', 'Job', 6,
     ['Python', 'Machine Learning', 'SQL', 'MLOps', 'Mock Interviews'],
     'Leads credit-risk ML pipelines at Fractal Analytics. Helps IITM BS students translate coursework into production-ready portfolios.',
     True, True, True),
    ('neha.s@alumni.example.org', 'Neha', 'Sharma', '19F100248', 2023, 'Analytics',
     'Product analytics & experimentation', 'Analytics Lead', 'Swiggy', 'Job', 5,
     ['SQL', 'Experimentation', 'A/B Testing', 'Tableau', 'Product Metrics'],
     'Heads marketplace conversion analytics at Swiggy. Coaches students on metric trees, SQL case rounds, and stakeholder storytelling.',
     True, True, True),
    ('priya.n@alumni.example.org', 'Priya', 'Nair', '20F100087', 2024, 'Software',
     'Backend systems & high-throughput APIs', 'SDE II', 'Amazon', 'Job', 4,
     ['Java', 'System Design', 'DSA', 'AWS', 'Microservices'],
     'Builds distributed fulfillment services at Amazon Bengaluru. Mentors final-year students for SDE interviews and system design rounds.',
     True, True, True),
    ('rohan.s@alumni.example.org', 'Rohan', 'Deshmukh', '20F100315', 2024, 'Higher Studies',
     'MS admissions in Germany & Europe', 'MS Researcher', 'TU Munich', 'Higher studies', 3,
     ['SOP Writing', 'TU9 Admissions', 'DAAD Scholarships', 'Research Proposals', 'GRE'],
     'Pursuing MS in Informatics at Technical University of Munich. Guides IITM BS graduates through European applications and scholarships.',
     True, True, True),
    ('vikram.r@alumni.example.org', 'Vikramaditya', 'Rao', '18F100044', 2022, 'Software',
     'Distributed systems & architecture', 'Staff Software Engineer', 'Google India', 'Job', 9,
     ['Go', 'Distributed Systems', 'React', 'Architecture', 'Code Reviews'],
     'Staff engineer working on cloud telemetry systems at Google Hyderabad. Enjoys mentoring students targeting core systems roles.',
     True, True, True),
    ('ananya.m@alumni.example.org', 'Ananya', 'Mishra', '19F100409', 2023, 'Data & ML',
     'Computer vision, NLP & LLMs', 'AI Research Scientist', 'Microsoft Research', 'Higher studies', 5,
     ['PyTorch', 'Transformers', 'GenAI', 'Research Papers', 'NLP'],
     'Works on multilingual LLM alignment at Microsoft Research Bengaluru. Advises students aiming for pre-doctoral and research tracks.',
     True, True, True),
    ('siddharth.p@alumni.example.org', 'Siddharth', 'Patel', '19F100518', 2023, 'Higher Studies',
     'Ph.D. admissions & US fellowships', 'Ph.D. Scholar', 'Stanford University', 'Higher studies', 4,
     ['Faculty Outreach', 'Publications', 'GRE', 'Research Statements', 'Fellowships'],
     'Doctoral researcher in computational statistics. Helps students structure research outreach and craft compelling statements of purpose.',
     True, True, True),
    ('tanvi.g@alumni.example.org', 'Tanvi', 'Sengupta', '19F100193', 2023, 'Product',
     'Product management & strategy', 'Senior Product Manager', 'Flipkart', 'Job', 6,
     ['Product Roadmaps', 'User Research', 'SQL', 'APM Prep', 'Prioritisation'],
     'Leads buyer checkout experience at Flipkart. Supports aspiring APMs with product teardowns, PRDs, and case interview practice.',
     True, True, True),
    ('karthik.v@alumni.example.org', 'Karthik', 'Venkataraman', '18F100271', 2022, 'Data & ML',
     'Real-time fraud ML & feature stores', 'Principal ML Engineer', 'Razorpay', 'Job', 7,
     ['Scikit-learn', 'PyTorch', 'Kafka', 'Feature Engineering', 'Python'],
     'Architects real-time payment risk models at Razorpay. Focuses on bridging ML theory with latency-constrained engineering.',
     True, True, True),
    ('meera.j@alumni.example.org', 'Meera', 'Joshi', '18F100095', 2022, 'Software',
     'Engineering leadership & fintech backends', 'Engineering Manager', 'Zerodha', 'Job', 8,
     ['PostgreSQL', 'Python', 'Django', 'System Design', 'Engineering Practices'],
     'Manages core ledger infrastructure teams at Zerodha. Mentors students on clean codebases, relational databases, and backend craft.',
     True, True, True),
    ('devansh.b@alumni.example.org', 'Devansh', 'Banerjee', '19F100334', 2023, 'Analytics',
     'Growth & payments funnel analytics', 'Staff Data Analyst', 'PhonePe', 'Job', 6,
     ['SQL', 'Power BI', 'Python', 'Cohort Analysis', 'Business Strategy'],
     'Drives retention analytics across merchant UPI workflows at PhonePe. Helps students refine analytical problem framing.',
     True, True, True),
    ('shreya.k@alumni.example.org', 'Shreya', 'Krishnamurthy', '20F100162', 2024, 'Product',
     'Product design & B2B SaaS UX', 'Lead Product Designer', 'Freshworks', 'Job', 5,
     ['Figma', 'Design Systems', 'Usability Testing', 'Prototyping', 'UX Portfolios'],
     'Designs enterprise CRM workflows at Freshworks Chennai. Guides students transitioning from frontend dev into product design.',
     True, True, True),
    ('pranav.t@alumni.example.org', 'Pranav', 'Trivedi', '19F100477', 2023, 'Product',
     'Zero-to-one startups & venture building', 'Co-founder & CTO', 'KrishiAI Labs', 'Venture', 6,
     ['MVP Building', 'Go-to-Market', 'Fundraising', 'Customer Discovery', 'Pitch Decks'],
     'IITM BS alumnus building precision agritech tools across Maharashtra. Mentors student founders validating their first paying users.',
     True, True, True),
    ('divya.r@alumni.example.org', 'Divya', 'Rajagopal', '21F100053', 2025, 'Higher Studies',
     'GATE CS & M.Tech admissions in India', 'M.Tech AI Scholar', 'IISc Bengaluru', 'Higher studies', 3,
     ['GATE CS', 'Algorithms', 'Linear Algebra', 'IISc Interviews', 'Exam Strategy'],
     'Cleared GATE DA & CS in top 1%. Helps IITM BS students balance semester projects alongside GATE preparation.',
     True, True, True),
    ('nikhil.c@alumni.example.org', 'Nikhil', 'Chatterjee', '18F100389', 2022, 'Software',
     'Cloud infrastructure, Docker & SRE', 'Cloud Architect', 'Zoho', 'Job', 7,
     ['Linux', 'Docker', 'Kubernetes', 'Terraform', 'CI/CD'],
     'Oversees multi-region SaaS reliability at Zoho Chennai. Mentors students keen on DevOps, Linux internals, and SRE careers.',
     True, True, True),
    ('ishita.a@alumni.example.org', 'Ishita', 'Agarwal', '20F100229', 2024, 'Analytics',
     'Quantitative risk & financial modelling', 'Quantitative Analyst', 'Goldman Sachs', 'Job', 4,
     ['Time Series', 'Credit Risk', 'Python', 'Statistics', 'Excel'],
     'Models market and credit risk metrics in Bengaluru. Coaches students on probability, statistics, and quant interviews.',
     True, True, True),
    ('harsha.m@alumni.example.org', 'Harshavardhan', 'Menon', '19F100604', 2023, 'Data & ML',
     'Ranking, personalization & RecSys', 'Applied Scientist', 'CRED', 'Job', 5,
     ['Recommender Systems', 'PyTorch', 'Embeddings', 'Python', 'A/B Testing'],
     'Works on merchant discovery and rewards ranking at CRED. Loves reviewing student ML projects end to end.',
     True, False, True),  # Temporarily toggled unavailable
    ('gayatri.n@alumni.example.org', 'Gayatri', 'Natarajan', '20F100412', 2024, 'Higher Studies',
     'CAT preparation & IIM admissions', 'MBA Candidate', 'IIM Ahmedabad', 'Higher studies', 4,
     ['CAT Strategy', 'Case Interviews', 'GD-PI', 'Profile Building', 'Consulting'],
     'Transitioned from analytics consulting to IIM Ahmedabad. Mentors IITM BS students planning management education.',
     True, True, True),
    # Unverified mentors awaiting IIC check
    ('varun.s@alumni.example.org', 'Varun', 'Saxena', '20F100590', 2024, 'Software',
     'High-scale Node & Go microservices', 'Senior Backend Engineer', 'Meesho', 'Job', 5,
     ['Go', 'Redis', 'Kafka', 'System Design', 'Backend'],
     'Scales order-routing microservices at Meesho. Recently nominated through IITM alumni outreach.',
     False, True, False),
    ('lakshmi.p@alumni.example.org', 'Lakshmi', 'Padmanabhan', '19F100701', 2023, 'Analytics',
     'Enterprise BI & data warehousing', 'Lead BI Consultant', 'Infosys Consulting', 'Job', 6,
     ['Snowflake', 'SQL', 'dbt', 'Power BI', 'Data Modelling'],
     'Builds executive analytics platforms for retail clients.',
     False, True, False),
]

STUDENTS = [
    ('hemant@ds.study.iitm.ac.in', 'Hemant', 'Dhayal', '21f100001', 'DEGREE', '8.62', ['Python', 'MLF', 'MLT', 'DL', 'SE'], 'APPROVED'),
    ('asha@ds.study.iitm.ac.in', 'Asha', 'Venkataraman', '21f100042', 'DEGREE', '8.95', ['Java', 'DSA', 'DBMS', 'MAD-II', 'System Design'], 'APPROVED'),
    ('kiran@ds.study.iitm.ac.in', 'Kiran', 'Kulkarni', '22f100118', 'DEGREE', '7.92', ['Python', 'PDSA', 'DBMS', 'MAD-I'], 'APPROVED'),
    ('rahul@ds.study.iitm.ac.in', 'Rahul', 'Mehta', '21f100209', 'DEGREE', '8.34', ['Maths-II', 'Stats-II', 'MLF', 'MLT'], 'APPROVED'),
    ('sneha@ds.study.iitm.ac.in', 'Sneha', 'Reddy', '21f100317', 'DEGREE', '9.24', ['Deep Learning', 'NLP', 'MLP', 'RL'], 'APPROVED'),
    ('aditya@ds.study.iitm.ac.in', 'Aditya', 'Nair', '22f100405', 'DEGREE', '7.85', ['Business Analytics', 'BDM', 'SQL', 'Tools in DS'], 'APPROVED'),
    ('anushka@ds.study.iitm.ac.in', 'Anushka', 'Tiwari', '22f100156', 'DEGREE', '8.51', ['MLF', 'MLT', 'MLP', 'Python'], 'APPROVED'),
    ('rishabh@ds.study.iitm.ac.in', 'Rishabh', 'Jain', '22f100289', 'DEGREE', '8.18', ['PDSA', 'Java', 'MAD-I', 'SE'], 'APPROVED'),
    ('nandini@ds.study.iitm.ac.in', 'Nandini', 'Iyer', '21f100491', 'DEGREE', '9.42', ['MLT', 'DL', 'NLP', 'AI Search'], 'APPROVED'),
    ('saurabh@ds.study.iitm.ac.in', 'Saurabh', 'Verma', '22f100534', 'DEGREE', '8.04', ['DBMS', 'MAD-I', 'MAD-II', 'System Commands'], 'APPROVED'),
    ('pooja@ds.study.iitm.ac.in', 'Pooja', 'Deshpande', '21f100612', 'DEGREE', '8.76', ['BDM', 'BA', 'MAD-II', 'Product Thinking'], 'APPROVED'),
    ('tushar@ds.study.iitm.ac.in', 'Tushar', 'Choudhary', '22f100678', 'DEGREE', '7.95', ['MAD-I', 'MAD-II', 'BDM', 'SE'], 'APPROVED'),
    ('shruti@ds.study.iitm.ac.in', 'Shruti', 'Hegde', '21f100720', 'DEGREE', '8.28', ['Stats-II', 'BA', 'MLF', 'Tools in DS'], 'APPROVED'),
    ('manish@ds.study.iitm.ac.in', 'Manish', 'Pillai', '22f100811', 'DEGREE', '8.65', ['PDSA', 'MLF', 'DL', 'Maths-II'], 'APPROVED'),
    ('riya@ds.study.iitm.ac.in', 'Riya', 'Chatterjee', '22f100894', 'DEGREE', '8.40', ['Business Analytics', 'Stats-II', 'BDM', 'Python'], 'APPROVED'),
    ('abhishek@ds.study.iitm.ac.in', 'Abhishek', 'Dubey', '21f100932', 'DEGREE', '9.08', ['MLT', 'MLP', 'DL', 'SE'], 'APPROVED'),
    ('keerthana@ds.study.iitm.ac.in', 'Keerthana', 'Balasubramanian', '21f100975', 'DEGREE', '9.35', ['PDSA', 'DBMS', 'MLT', 'DL'], 'APPROVED'),
    ('gaurav@ds.study.iitm.ac.in', 'Gaurav', 'Malhotra', '21f101021', 'DEGREE', '8.12', ['Java', 'MAD-I', 'MAD-II', 'SE'], 'APPROVED'),
    ('pallavi@ds.study.iitm.ac.in', 'Pallavi', 'Joshi', '21f101089', 'DEGREE', '8.79', ['Stats-II', 'BA', 'BDM', 'MLF'], 'APPROVED'),
    ('vignesh@ds.study.iitm.ac.in', 'Vigneshwaran', 'Sundaram', '21f101140', 'DEGREE', '8.88', ['MLF', 'MLT', 'DL', 'System Commands'], 'APPROVED'),
    ('mehak@ds.study.iitm.ac.in', 'Mehak', 'Kapoor', '22f101195', 'DEGREE', '8.64', ['MLF', 'MLT', 'Algorithms', 'Linear Algebra'], 'APPROVED'),
    ('deepak@ds.study.iitm.ac.in', 'Deepak', 'Verma', '22f101230', 'DEGREE', '8.22', ['Business Analytics', 'Stats-II', 'BDM', 'SQL'], 'APPROVED'),
    ('nikhita@ds.study.iitm.ac.in', 'Nikhita', 'Rao', '22f101288', 'DEGREE', '8.71', ['Product Thinking', 'BDM', 'MAD-II', 'SQL'], 'APPROVED'),
    ('prateek@ds.study.iitm.ac.in', 'Prateek', 'Bansal', '21f101315', 'DEGREE', '8.48', ['MLF', 'MLT', 'Deep Learning', 'Python'], 'APPROVED'),
    # Pending & Rejected students
    ('diya@ds.study.iitm.ac.in', 'Diya', 'Sengupta', '23f100215', 'DEGREE', '8.54', ['Python', 'PDSA', 'DBMS', 'MAD-I'], 'PENDING'),
    ('arnav@ds.study.iitm.ac.in', 'Arnav', 'Kapoor', '23f100442', 'DEGREE', '7.76', ['Maths-II', 'Stats-II', 'MLF'], 'PENDING'),
    ('charvi@ds.study.iitm.ac.in', 'Charvi', 'Nambiar', '24f100108', 'DIPLOMA', '8.10', ['Programming Concepts', 'DBMS Basics'], 'PENDING'),
    ('tejaswini@ds.study.iitm.ac.in', 'Tejaswini', 'Pawar', '23f100899', 'DEGREE', '7.45', ['Python', 'Stats-I', 'Maths-I'], 'REJECTED'),
]

KNOWLEDGE_ARTICLES = [
    ('Student Registration & Academic Approval', 'ALL',
     'Students register with their IITM email address (@ds.study.iitm.ac.in), roll number, program level (Degree or Diploma), completed courses, and optional CGPA. '
     'An IIC administrator reviews and approves academic records before a student can submit mentoring requests; Degree-level approved students are eligible to request a mentor. '
     'Once approved, academic records are locked; if rejected, students can edit their profile with the feedback shown and resubmit for review.'),
    ('How Mentor Matching Works at Sangam', 'ALL',
     'Sangam follows a strict one-to-one mentorship model: each student can have at most one open mentoring request and one active mentorship at a time, and each mentor can guide one active mentee at a time. '
     'Submit a mentoring request describing your pathway (Job, Higher Studies, Venture, or Unsure), domain, background, and a specific problem statement of at least 80 characters. '
     'You may optionally nominate a preferred mentor from Discover Mentors, but preferences never bypass IIC review. IIC uses advisory skill matching, sends a 7-day availability check to a verified available mentor, and creates the pairing only after mentor confirmation and final IIC approval.'),
    ('Shared Goals: Adding, Editing & Completing', 'ALL',
     'Each active mentorship supports up to three shared goals (slots 1 to 3), each with a title and target date. '
     'In Meetings & Goals (for students) or Mentorship Workspace (for mentors), either participant can add a goal, check/uncheck a goal to mark it complete, edit a goal title or target date using the pencil edit button, or delete a goal to free up a slot.'),
    ('Meetings, Confirmation & Google Calendar', 'ALL',
     'Either the student or mentor can log past meetings with a date, duration (1 to 720 minutes), format (Video, In person, Phone, Text), and outcome (Held, Cancelled, No show). '
     'Meetings logged by students require mentor confirmation; meetings logged or scheduled by mentors are confirmed automatically. '
     'Mentors can also schedule, reschedule, or cancel upcoming sessions and connect Google Calendar under Calendar & Meetings to send invites and Google Meet links. Conversation content is never recorded.'),
    ('Withdrawing Requests & Changing Mentors', 'ALL',
     'Students can withdraw an open mentoring request (Submitted, Under review, or Waiting) at any time from My Requests, which automatically expires any pending availability checks. '
     'If an active mentorship is not a good fit, submit feedback under Meetings & Goals / My Mentorship choosing "Ask for a different mentor"; IIC reviews the request and can reassign or close the mentorship so you can be matched again.'),
    ('Career Outcomes & Private Feedback', 'ALL',
     'Students record milestone outcomes achieved during mentorship — such as Interview cleared, Internship secured, Job offer, Admission, Venture milestone, or Other — along with the date achieved and a brief note. '
     'Both students and mentors can submit confidential written feedback to IIC (General, Fortnightly progress update, Ask for a different mentor, or Closing feedback). Sangam does not use star ratings.'),
    ('Privacy & Session Logging Policy', 'ALL',
     'Sangam is built around strict confidentiality: conversation transcripts, private messages, and Ask Sangam queries are NEVER saved in databases, logs, or analytics, and personal details (emails, phones, roll numbers) are stripped before any AI call. '
     'The workspace records only structured milestones — session dates, durations, completion status, shared goals, and career outcomes. '
     'Student and mentor email addresses are revealed to each other only after formal IIC match approval.'),
    ('Pathway Compass: Job Placement vs Higher Studies', 'STUDENT',
     'Deciding between full-time roles and graduate school depends on your Degree-level coursework progress, project depth, financial timeline, and research inclination. '
     'For MS abroad (US/Germany), plan SOPs, LORs, and GRE/IELTS at least 6 months ahead of winter deadlines. '
     'For Data & Software roles, prioritize 2 end-to-end deployed projects, SQL/DSA fluency, and mock interviews.'),
    ('Mentor Handbook: Verification, Availability & 6-Week Cohorts', 'MENTOR',
     'Alumni mentors are invited and verified by IIC against alumni records before appearing in Discover Mentors or receiving availability checks. '
     'You can toggle your availability off anytime in your profile when busy, and confirm or decline incoming availability requests within 7 days (mentee contact details remain hidden until final IIC approval). '
     'During an active mentorship, agree on up to 3 concrete goals, meet fortnightly for 45–60 minutes, confirm student-logged meetings, optionally draft AI session summaries (nothing is stored unless you confirm), and send fortnightly progress feedback to IIC.'),
    ('Preparing Your Resume & GitHub Before Session 1', 'STUDENT',
     'Make the most of your mentor’s time by sharing a clean 1-page resume, links to 2 well-documented GitHub repositories with architecture READMEs, '
     'and 3 specific questions ahead of your kickoff session.'),
    ('IIC Operations: Approvals, Alerts, Insights & Exports', 'ADMIN',
     'IIC administrators verify student academic records, approve alumni mentors, review mentorship requests with advisory AI priority and Confluence mentor suggestions, and give final match approval. '
     'When an active mentorship crosses 14 days without a confirmed meeting or misses fortnightly mentor progress feedback, Sangam raises an alert in Monitoring & Alerts. IIC can also export pair-level metrics to CSV and inspect the Audit Log; conversation content is never stored or exported.'),
]


class Command(BaseCommand):
    help = 'Seed realistic long-running Indian institutional dataset for Sangam'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Clear existing Sangam domain data and re-seed from scratch')

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()

        # Auto-reset if old placeholder "Demo" last names exist or --reset is explicitly passed
        has_demo_names = User.objects.filter(last_name__iexact='Demo').exists()
        if options['reset'] or has_demo_names:
            self.stdout.write('Clearing previous seed records...')
            AuditLog.objects.all().delete()
            Notification.objects.all().delete()
            Alert.objects.all().delete()
            Feedback.objects.all().delete()
            Outcome.objects.all().delete()
            Meeting.objects.all().delete()
            Goal.objects.all().delete()
            MatchSuggestionAudit.objects.all().delete()
            AIRequestAssessment.objects.all().delete()
            Mentorship.objects.all().delete()
            AvailabilityCheck.objects.all().delete()
            MentoringRequest.objects.all().delete()
            KnowledgeArticle.objects.all().delete()
            StudentProfile.objects.all().delete()
            MentorProfile.objects.all().delete()
            User.objects.all().delete()

        # 1. IIC Administrators
        iic, _ = User.objects.update_or_create(
            email='iic.admin@iitm.ac.in',
            defaults={'role': 'ADMIN', 'is_staff': True, 'is_superuser': True, 'first_name': 'Kavita', 'last_name': 'Subramanian'}
        )
        iic.set_password(PASSWORD)
        iic.save()

        iic_staff, _ = User.objects.update_or_create(
            email='iic.staff@iitm.ac.in',
            defaults={'role': 'ADMIN', 'is_staff': True, 'is_superuser': False, 'first_name': 'Raghavendra', 'last_name': 'Iyer'}
        )
        iic_staff.set_password(PASSWORD)
        iic_staff.save()

        # 2. Alumni Mentors
        mentors_dict = {}
        for idx, (email, first, last, roll, grad_year, domain, specialty, role, company, path, years, skills, bio, verified, available, discoverable) in enumerate(MENTORS):
            user, _ = User.objects.update_or_create(
                email=email,
                defaults={'role': 'MENTOR', 'first_name': first, 'last_name': last, 'is_active': True}
            )
            user.set_password(PASSWORD)
            user.save()
            MentorProfile.objects.update_or_create(
                user=user,
                defaults={
                    'alumni_roll_number': roll,
                    'graduation_year': grad_year,
                    'domain': domain,
                    'specialty': specialty,
                    'current_role': role,
                    'company': company,
                    'career_path': path,
                    'experience_years': years,
                    'skills': skills,
                    'bio': bio,
                    'is_verified': verified,
                    'is_available': available,
                    'is_discoverable': discoverable,
                    'invited_by': iic,
                }
            )
            mentors_dict[email] = user

        # 3. Students
        students_dict = {}
        for idx, (email, first, last, roll, level, cgpa, courses, status) in enumerate(STUDENTS):
            user, _ = User.objects.update_or_create(
                email=email,
                defaults={'role': 'STUDENT', 'first_name': first, 'last_name': last, 'is_active': True}
            )
            user.set_password(PASSWORD)
            user.save()
            rejection_reason = (
                "Submitted roll number does not match the current term's Degree registration sheet; please verify and re-save."
                if status == 'REJECTED' else ''
            )
            created_days_ago = 175 - (idx * 6) if status == 'APPROVED' else (2 if status == 'PENDING' else 18)
            sp, _ = StudentProfile.objects.update_or_create(
                user=user,
                defaults={
                    'iitm_roll_number': roll,
                    'level': level,
                    'courses': courses,
                    'cgpa': cgpa,
                    'approval_status': status,
                    'rejection_reason': rejection_reason,
                    'approved_by': iic if status == 'APPROVED' else None,
                    'approved_at': make_dt(today - timedelta(days=max(1, created_days_ago - 1))) if status == 'APPROVED' else None,
                }
            )
            StudentProfile.objects.filter(pk=sp.pk).update(created_at=make_dt(today - timedelta(days=max(1, created_days_ago))))
            students_dict[email] = user

        # Skip duplicating timeline data if requests already exist (unless reset)
        if MentoringRequest.objects.exists():
            for title, audience, content in KNOWLEDGE_ARTICLES:
                KnowledgeArticle.objects.update_or_create(
                    title=title,
                    defaults={'audience': audience, 'is_published': True, 'content': content}
                )
            self.stdout.write(self.style.SUCCESS('Sangam dataset verified and up to date.'))
            return

        # ------------------------------------------------------------------
        # 4. 9 Historical Completed (CLOSED) Mentorships spanning last 6 months
        # ------------------------------------------------------------------
        closed_cohorts = [
            # (student_email, mentor_email, pathway, domain, start_days_ago, duration_days, problem, goals, meeting_offsets, outcome_kind, outcome_note, closing_reason)
            (
                'keerthana@ds.study.iitm.ac.in', 'karthik.v@alumni.example.org', 'JOB', 'Data & ML', 162, 56,
                'Looking to transition my MLT coursework projects into scalable feature pipelines and prepare for fintech ML engineer interviews.',
                [('Build end-to-end fraud scoring microservice with FastAPI', True),
                 ('Benchmark latency & drift monitoring dashboards', True),
                 ('Complete 3 mock ML system design interviews', True)],
                [158, 145, 132, 119, 108],
                Outcome.Kind.JOB, 'Accepted Machine Learning Engineer offer at Razorpay (Bengaluru)',
                'All 3 shared goals achieved; student accepted full-time ML Engineer offer.'
            ),
            (
                'gaurav@ds.study.iitm.ac.in', 'vikram.r@alumni.example.org', 'JOB', 'Software', 148, 52,
                'Need structured coaching on distributed caching, database indexing, and clean Go/Java services for product company SDE roles.',
                [('Refactor URL shortener with Redis write-through cache', True),
                 ('Practice 40 graph and dynamic programming patterns', True),
                 ('Conduct 2 architecture deep-dive mock sessions', True)],
                [144, 131, 118, 104, 97],
                Outcome.Kind.JOB, 'Joined Atlassian Bengaluru as Associate Software Engineer',
                'Completed backend engineering mentorship with placement offer.'
            ),
            (
                'pallavi@ds.study.iitm.ac.in', 'neha.s@alumni.example.org', 'JOB', 'Analytics', 135, 48,
                'Want to sharpen SQL window functions, A/B experimentation framing, and product metrics for consumer-tech analyst roles.',
                [('Solve 30 multi-table cohort retention SQL queries', True),
                 ('Design experimentation metric tree for food delivery funnel', True),
                 ('Run 2 timed product analytics case interviews', True)],
                [131, 119, 107, 93],
                Outcome.Kind.INTERNSHIP, 'Secured Product Analytics Internship at Swiggy',
                'Mentorship goals completed; internship offer secured.'
            ),
            (
                'vignesh@ds.study.iitm.ac.in', 'divya.r@alumni.example.org', 'HIGHER_STUDIES', 'Higher Studies', 124, 60,
                'Planning to attempt GATE DA & CS alongside my final-term IITM BS electives and need a weekly revision schedule.',
                [('Finish Algorithms, OS, and Linear Algebra PYQ sets', True),
                 ('Analyze 6 full-length timed mock test error logs', True),
                 ('Prepare IISc M.Tech interview concept summary notes', True)],
                [120, 106, 92, 78, 66],
                Outcome.Kind.HIGHER_STUDIES, 'Shortlisted in top 1% for IISc Bengaluru M.Tech AI interview',
                'Preparation roadmap completed successfully ahead of exam window.'
            ),
            (
                'rahul@ds.study.iitm.ac.in', 'siddharth.p@alumni.example.org', 'HIGHER_STUDIES', 'Higher Studies', 112, 42,
                'Seeking early feedback on structuring my research CV and understanding how to frame IITM BS capstone work for grad school.',
                [('Audit undergraduate research projects for paper framing', True),
                 ('Shortlist 8 faculty labs across Europe and US', True),
                 ('Draft first version of academic Statement of Purpose', True)],
                [108, 95, 81, 72],
                Outcome.Kind.INTERVIEW, 'Invited for pre-doctoral research interview at IIIT Hyderabad',
                'Initial research preparation cohort completed cleanly.'
            ),
            (
                'aditya@ds.study.iitm.ac.in', 'devansh.b@alumni.example.org', 'JOB', 'Analytics', 98, 45,
                'Need help converting my Business Data Management capstone into crisp business-impact bullets and Power BI storytelling.',
                [('Rebuild BDM supply-chain dashboard with executive KPIs', True),
                 ('Revise resume with quantified business metrics', True),
                 ('Complete 2 mock stakeholder presentation rounds', True)],
                [94, 80, 67, 55],
                Outcome.Kind.INTERNSHIP, 'Cleared Business Analyst internship interview at Deloitte India',
                'Resume and BDM portfolio milestones completed.'
            ),
            (
                'sneha@ds.study.iitm.ac.in', 'harsha.m@alumni.example.org', 'JOB', 'Data & ML', 86, 44,
                'Interested in personalization and ranking models; want guidance on building an embedding-based recommender demo.',
                [('Train two-tower retrieval baseline on MovieLens/retail data', True),
                 ('Evaluate NDCG@10 and cold-start mitigation strategies', True),
                 ('Review ML applied scientist interview expectations', True)],
                [82, 68, 56, 43],
                Outcome.Kind.INTERVIEW, 'Cleared Applied Scientist technical screening at CRED',
                'Completed recommendation systems mentoring sprint.'
            ),
            (
                'pooja@ds.study.iitm.ac.in', 'shreya.k@alumni.example.org', 'JOB', 'Product', 74, 42,
                'Looking to bridge my MAD-II software skills into associate product management and user-journey thinking.',
                [('Complete 2 end-to-end product teardown decks', True),
                 ('Conduct 5 structured user discovery interviews', True),
                 ('Practice prioritization frameworks (RICE, Kano)', True)],
                [70, 57, 45, 34],
                Outcome.Kind.INTERNSHIP, 'Received APM Summer Internship offer at Freshworks',
                'All product discovery goals completed with internship offer.'
            ),
            (
                'hemant@ds.study.iitm.ac.in', 'nikhil.c@alumni.example.org', 'JOB', 'Software', 152, 50,
                'Wanted guidance containerizing full-stack Django and React applications cleanly with CI/CD pipelines and Linux debugging.',
                [('Containerize multi-service backend with Docker Compose', True),
                 ('Configure GitHub Actions automated lint & test pipeline', True),
                 ('Benchmark PostgreSQL connection pooling and latency', True)],
                [148, 134, 120, 105],
                Outcome.Kind.OTHER, 'Deployed production-ready full-stack project architecture',
                'Completed DevOps & cloud fundamentals cohort before specializing in ML.'
            ),
        ]

        for s_email, m_email, pathway, domain, start_ago, dur_days, problem, goals, mtg_offsets, out_kind, out_note, close_reason in closed_cohorts:
            st = students_dict[s_email]
            mn = mentors_dict[m_email]
            sub_dt = make_dt(today - timedelta(days=start_ago + 5), 10, 15)
            start_dt = make_dt(today - timedelta(days=start_ago), 15, 30)
            end_dt = make_dt(today - timedelta(days=start_ago - dur_days), 18, 0)

            req = MentoringRequest.objects.create(
                student=st, pathway=pathway, domain=domain,
                background=f'Degree student ({st.student_profile.cgpa} CGPA), completed core IITM BS courses.',
                problem_statement=problem, preferred_mentor=mn, status='CLOSED'
            )
            MentoringRequest.objects.filter(pk=req.pk).update(submitted_at=sub_dt, updated_at=end_dt)

            chk = AvailabilityCheck.objects.create(
                request=req, mentor=mn, status='USED',
                sent_at=sub_dt + timedelta(days=1),
                expires_at=sub_dt + timedelta(days=8),
                responded_at=sub_dt + timedelta(days=3),
            )
            pair = Mentorship.objects.create(
                request=req, availability_check=chk, student=st, mentor=mn,
                approved_by=iic, status='CLOSED', started_at=start_dt,
                closed_at=end_dt, closing_reason=close_reason
            )

            for slot, (g_title, done) in enumerate(goals, start=1):
                Goal.objects.create(
                    mentorship=pair, slot=slot, title=g_title,
                    target_date=today - timedelta(days=max(1, start_ago - (slot * 14))),
                    completed=done,
                    completed_at=make_dt(today - timedelta(days=max(1, start_ago - (slot * 13)))) if done else None
                )

            for m_off in mtg_offsets:
                Meeting.objects.create(
                    mentorship=pair, session_date=today - timedelta(days=m_off),
                    duration_minutes=45 if m_off % 2 == 0 else 60,
                    status='HELD', logged_by=mn, mentor_confirmed=True
                )

            fb1 = Feedback.objects.create(
                mentorship=pair, author=mn, kind=Feedback.Kind.PROGRESS,
                text='Strong execution between fortnightly calls. Candidate iterates rapidly on technical review comments.'
            )
            set_created_at(Feedback, fb1.pk, start_dt + timedelta(days=16))

            fb2 = Feedback.objects.create(
                mentorship=pair, author=st, kind=Feedback.Kind.CLOSING,
                text='The structured milestones and mock evaluations made a huge difference in building real confidence.'
            )
            set_created_at(Feedback, fb2.pk, end_dt)

            Outcome.objects.create(
                mentorship=pair, kind=out_kind,
                achieved_on=today - timedelta(days=max(1, start_ago - dur_days + 2)),
                note=out_note
            )

            a1 = AuditLog.objects.create(actor=st, action='REQUEST_CREATED', entity_type='MentoringRequest', entity_id=req.pk, details={'domain': domain})
            set_created_at(AuditLog, a1.pk, sub_dt)
            a2 = AuditLog.objects.create(actor=iic, action='MATCH_APPROVED', entity_type='Mentorship', entity_id=pair.pk, details={'request_id': req.pk})
            set_created_at(AuditLog, a2.pk, start_dt)
            a3 = AuditLog.objects.create(actor=iic, action='MENTORSHIP_CLOSED', entity_type='Mentorship', entity_id=pair.pk, details={'reason': close_reason})
            set_created_at(AuditLog, a3.pk, end_dt)

        # ------------------------------------------------------------------
        # 5. 6 Active Mentorships in progress
        # ------------------------------------------------------------------
        active_cohorts = [
            (
                'hemant@ds.study.iitm.ac.in', 'arjun.k@alumni.example.org', 'JOB', 'Data & ML', 36,
                'Seeking guidance on productionizing ML workflows, optimizing SQL analytical queries, and preparing for senior data scientist technical rounds.',
                [('Pick target Data Science roles & dissect job descriptions', True, 24),
                 ('Refactor ML pipeline portfolio projects with unit tests', True, 12),
                 ('Conduct full-length mock ML & SQL technical interview', False, None)],
                [32, 22, 11, 4],
                (Outcome.Kind.INTERVIEW, 6, 'Cleared technical ML & SQL case study round at Fractal Analytics'),
                'Arjun gave crisp, practical feedback on feature leakage, indexing trade-offs, and model monitoring.',
                False
            ),
            (
                'asha@ds.study.iitm.ac.in', 'priya.n@alumni.example.org', 'JOB', 'Software', 32,
                'Preparing for SDE-1 campus & off-campus placement drives; looking for mentorship on Java concurrency and system design fundamentals.',
                [('Solve 50 curated Graph & DP interview problems', True, 18),
                 ('Design a distributed rate-limiter and cache architecture', True, 7),
                 ('Complete two timed mock coding + LLD interviews', False, None)],
                [28, 16, 5],
                (Outcome.Kind.INTERVIEW, 3, 'Shortlisted for Amazon SDE-1 final interview loop'),
                'Consistently meeting weekly problem targets; ready for system design drills.',
                False
            ),
            (
                'saurabh@ds.study.iitm.ac.in', 'meera.j@alumni.example.org', 'JOB', 'Software', 28,
                'Want to deepen backend engineering skills in Django, PostgreSQL transaction safety, and resilient API error handling.',
                [('Build idempotent payment webhook worker in Django', True, 10),
                 ('Profile N+1 queries and add database indexing benchmarks', False, None),
                 ('Write integration tests for concurrency edge cases', False, None)],
                [24, 10],
                None,
                'Good grasp of relational modeling; focusing next on transaction isolation levels.',
                False
            ),
            (
                'nandini@ds.study.iitm.ac.in', 'ananya.m@alumni.example.org', 'HIGHER_STUDIES', 'Data & ML', 44,
                'Aiming for pre-doctoral research fellowships in NLP & multilingual AI; need help polishing my research portfolio and faculty outreach.',
                [('Benchmark Indic-language fine-tuning ablation study', True, 26),
                 ('Draft 2-page research proposal on low-resource retrieval', True, 11),
                 ('Finalize cold outreach emails to 6 AI research labs', False, None)],
                [40, 29, 17, 6],
                (Outcome.Kind.HIGHER_STUDIES, 8, 'Shortlisted for Microsoft Research / IISc pre-doc fellowship round'),
                'Strong experimental rigor in ablation experiments; refining paper abstract now.',
                False
            ),
            (
                'tushar@ds.study.iitm.ac.in', 'pranav.t@alumni.example.org', 'VENTURE', 'Product', 10,
                'Building a hyperlocal campus skill-exchange MVP with three classmates and looking for guidance on user discovery and pricing.',
                [('Interview 15 target student users before writing code', True, 5),
                 ('Ship narrow MVP landing workflow & measure retention', False, None)],
                [8, 2],
                (Outcome.Kind.VENTURE, 1, 'Onboarded 40 active beta users across IITM BS study groups'),
                'Great early customer conversations; narrowing MVP scope to avoid overbuilding.',
                False
            ),
            (
                'vignesh@ds.study.iitm.ac.in', 'nikhil.c@alumni.example.org', 'JOB', 'Software', 5,
                'Looking for practical SRE mentoring on Kubernetes cluster observability, Terraform state isolation, and CI pipelines.',
                [('Provision reproducible staging cluster with Terraform', False, None),
                 ('Instrument Prometheus & Grafana latency dashboards', False, None)],
                [3],
                None,
                'Kickoff session aligned infrastructure goals and weekly lab deliverables.',
                False
            ),
            (
                'shruti@ds.study.iitm.ac.in', 'devansh.b@alumni.example.org', 'JOB', 'Analytics', 29,
                'Looking for structured practice in product funnel analysis, cohort retention SQL, and BI case presentations for analyst placements.',
                [('Audit Swiggy/UPI retention cohort notebook', False, None),
                 ('Prepare 10-minute executive walkthrough deck', False, None)],
                [25, 19],  # Last meeting 19 days ago -> triggers INACTIVITY + FEEDBACK_DUE
                None,
                '',
                True
            ),
        ]

        inactive_pair = None
        for s_email, m_email, pathway, domain, start_ago, problem, goals, mtg_offsets, outcome_info, fb_note, needs_alert in active_cohorts:
            st = students_dict[s_email]
            mn = mentors_dict[m_email]
            sub_dt = make_dt(today - timedelta(days=start_ago + 4), 11, 0)
            start_dt = make_dt(today - timedelta(days=start_ago), 16, 0)

            req = MentoringRequest.objects.create(
                student=st, pathway=pathway, domain=domain,
                background=f'Degree student ({st.student_profile.cgpa} CGPA), completed {", ".join(st.student_profile.courses[:4])}.',
                problem_statement=problem, preferred_mentor=mn, status='MATCHED'
            )
            MentoringRequest.objects.filter(pk=req.pk).update(submitted_at=sub_dt, updated_at=start_dt)

            chk = AvailabilityCheck.objects.create(
                request=req, mentor=mn, status='USED',
                sent_at=sub_dt + timedelta(days=1),
                expires_at=sub_dt + timedelta(days=8),
                responded_at=sub_dt + timedelta(days=2),
            )
            pair = Mentorship.objects.create(
                request=req, availability_check=chk, student=st, mentor=mn,
                approved_by=iic, status='ACTIVE', started_at=start_dt
            )
            if needs_alert:
                inactive_pair = pair

            for slot, (g_title, done, done_ago) in enumerate(goals, start=1):
                Goal.objects.create(
                    mentorship=pair, slot=slot, title=g_title,
                    target_date=today + timedelta(days=14 * slot) if not done else today - timedelta(days=done_ago),
                    completed=done,
                    completed_at=make_dt(today - timedelta(days=done_ago)) if done and done_ago else None
                )

            for idx_m, m_off in enumerate(mtg_offsets):
                Meeting.objects.create(
                    mentorship=pair, session_date=today - timedelta(days=m_off),
                    duration_minutes=45 if idx_m % 2 == 0 else 60,
                    status='HELD', logged_by=mn,
                    mentor_confirmed=(not needs_alert or idx_m == 0)
                )

            if fb_note:
                fb = Feedback.objects.create(
                    mentorship=pair, author=mn if s_email != 'hemant@ds.study.iitm.ac.in' else st,
                    kind=Feedback.Kind.PROGRESS, text=fb_note
                )
                set_created_at(Feedback, fb.pk, make_dt(today - timedelta(days=5)))
                if s_email == 'hemant@ds.study.iitm.ac.in':
                    fb_mn = Feedback.objects.create(
                        mentorship=pair, author=mn,
                        kind=Feedback.Kind.PROGRESS,
                        text='Strong progress on ML pipeline refactoring and unit tests; moving into mock interview preparation next.'
                    )
                    set_created_at(Feedback, fb_mn.pk, make_dt(today - timedelta(days=4)))

            if outcome_info:
                o_kind, o_ago, o_note = outcome_info
                Outcome.objects.create(mentorship=pair, kind=o_kind, achieved_on=today - timedelta(days=o_ago), note=o_note)

            a1 = AuditLog.objects.create(actor=st, action='REQUEST_CREATED', entity_type='MentoringRequest', entity_id=req.pk, details={'domain': domain})
            set_created_at(AuditLog, a1.pk, sub_dt)
            a2 = AuditLog.objects.create(actor=iic, action='AVAILABILITY_SENT', entity_type='AvailabilityCheck', entity_id=chk.pk, details={'request_id': req.pk, 'mentor_id': mn.pk})
            set_created_at(AuditLog, a2.pk, sub_dt + timedelta(days=1))
            a3 = AuditLog.objects.create(actor=iic, action='MATCH_APPROVED', entity_type='Mentorship', entity_id=pair.pk, details={'request_id': req.pk})
            set_created_at(AuditLog, a3.pk, start_dt)

            Notification.objects.create(
                recipient=st, title='Mentor match approved',
                message=f'IIC has approved your mentorship with {mn.get_full_name()}. Contact details are now visible in My Mentorship.',
                is_read=True
            )
            Notification.objects.create(
                recipient=mn, title='Mentorship approved',
                message=f'IIC has approved your mentorship with {st.get_full_name()}. Student contact details are now available in your workspace.',
                is_read=(not needs_alert)
            )

        # ------------------------------------------------------------------
        # 6. Open Pipeline: Confirmed (awaiting IIC approval), Pending Mentor, Declined/Waiting, Submitted/Under Review, Withdrawn
        # ------------------------------------------------------------------
        # A) 5 Confirmed Availability Checks ready for IIC approval
        for s_email, m_email, pathway, domain, days_ago, problem in [
            ('rahul@ds.study.iitm.ac.in', 'rohan.s@alumni.example.org', 'HIGHER_STUDIES', 'Higher Studies', 5,
             'I need assistance refining my Statement of Purpose (SOP), shortlisting TU9 universities in Germany, and checking DAAD scholarship deadlines before December 20.'),
            ('pooja@ds.study.iitm.ac.in', 'tanvi.g@alumni.example.org', 'JOB', 'Product', 4,
             'Preparing for Associate Product Manager interviews in January and need structured feedback on product sense cases and metric prioritization.'),
            ('keerthana@ds.study.iitm.ac.in', 'siddharth.p@alumni.example.org', 'HIGHER_STUDIES', 'Higher Studies', 4,
             'Planning US & European Ph.D. and MS-by-research applications in ML and need feedback on faculty outreach emails and research statement framing.'),
            ('gaurav@ds.study.iitm.ac.in', 'shreya.k@alumni.example.org', 'JOB', 'Product', 3,
             'Looking to pivot from backend engineering into B2B SaaS product roles and need guidance on UX case studies and product teardowns.'),
            ('sneha@ds.study.iitm.ac.in', 'karthik.v@alumni.example.org', 'HIGHER_STUDIES', 'Data & ML', 2,
             'Seeking guidance on framing my deep learning capstone into a production ML benchmark or workshop paper for AI research fellowships.'),
        ]:
            st = students_dict[s_email]
            mn = mentors_dict[m_email]
            sub_dt = make_dt(today - timedelta(days=days_ago), 10, 0)
            req = MentoringRequest.objects.create(
                student=st, pathway=pathway, domain=domain,
                background=f'Degree student ({st.student_profile.cgpa} CGPA).',
                problem_statement=problem, preferred_mentor=mn, status='UNDER_REVIEW'
            )
            MentoringRequest.objects.filter(pk=req.pk).update(submitted_at=sub_dt, updated_at=sub_dt + timedelta(days=2))
            chk = AvailabilityCheck.objects.create(
                request=req, mentor=mn, status='CONFIRMED',
                sent_at=sub_dt + timedelta(days=1),
                expires_at=timezone.now() + timedelta(days=30),
                responded_at=sub_dt + timedelta(days=2),
            )
            assess_request_priority(req)
            Notification.objects.create(
                recipient=iic, title='Mentor confirmed availability',
                message=f'{mn.get_full_name()} confirmed availability for request #{req.pk} ({domain}). Ready for final IIC approval.'
            )

        # B) 5 Pending Availability Checks (waiting on mentor response)
        for s_email, m_email, pathway, domain, days_ago, problem in [
            ('aditya@ds.study.iitm.ac.in', 'neha.s@alumni.example.org', 'JOB', 'Analytics', 3,
             'Looking to transition from my summer analytics internship prep into full-time Business Analyst interviews using SQL case frameworks and dashboards.'),
            ('rishabh@ds.study.iitm.ac.in', 'vikram.r@alumni.example.org', 'JOB', 'Software', 2,
             'Seeking guidance on writing concurrent backend services in Go and cracking problem-solving rounds for product engineering teams.'),
            ('pallavi@ds.study.iitm.ac.in', 'ishita.a@alumni.example.org', 'JOB', 'Analytics', 2,
             'Transitioning into quantitative financial risk analytics and need structured mock guidance on time-series modelling and credit risk cases.'),
            ('mehak@ds.study.iitm.ac.in', 'divya.r@alumni.example.org', 'HIGHER_STUDIES', 'Higher Studies', 1,
             'Preparing for GATE CS and DA alongside final-year IITM BS courses and looking for a realistic weekly revision and mock-test plan.'),
            ('deepak@ds.study.iitm.ac.in', 'gayatri.n@alumni.example.org', 'HIGHER_STUDIES', 'Higher Studies', 1,
             'Planning management analytics and IIM MBA applications next cycle; seeking feedback on profile storytelling and case-interview readiness.'),
        ]:
            st = students_dict[s_email]
            mn = mentors_dict[m_email]
            sub_dt = make_dt(today - timedelta(days=days_ago), 14, 20)
            req = MentoringRequest.objects.create(
                student=st, pathway=pathway, domain=domain,
                background=f'Degree student ({st.student_profile.cgpa} CGPA).',
                problem_statement=problem, preferred_mentor=mn, status='UNDER_REVIEW'
            )
            MentoringRequest.objects.filter(pk=req.pk).update(submitted_at=sub_dt, updated_at=sub_dt + timedelta(days=1))
            AvailabilityCheck.objects.create(
                request=req, mentor=mn, status='PENDING',
                sent_at=sub_dt + timedelta(days=1),
                expires_at=timezone.now() + timedelta(days=30),
            )
            assess_request_priority(req)
            Notification.objects.create(
                recipient=mn, title='Mentoring availability check',
                message=f'Please review a new {domain} mentoring request within 7 days.'
            )

        # C) 2 Declined / WAITING requests (showing history + waiting queue)
        for s_email, m_email, pathway, domain, days_ago, problem, reason in [
            ('anushka@ds.study.iitm.ac.in', 'ishita.a@alumni.example.org', 'JOB', 'Data & ML', 9,
             'Need guidance on structuring an end-to-end credit risk scoring project and preparing for ML modeling interviews.',
             'Wrapping up quarterly model audit this week; happy to mentor again next month.'),
            ('manish@ds.study.iitm.ac.in', 'siddharth.p@alumni.example.org', 'HIGHER_STUDIES', 'Higher Studies', 8,
             'Looking for feedback on contacting machine learning professors in Europe and the US for summer research internships.',
             'Travelling for NeurIPS conference presentations through mid-December.'),
        ]:
            st = students_dict[s_email]
            mn = mentors_dict[m_email]
            sub_dt = make_dt(today - timedelta(days=days_ago), 9, 30)
            req = MentoringRequest.objects.create(
                student=st, pathway=pathway, domain=domain,
                background=f'Degree student ({st.student_profile.cgpa} CGPA).',
                problem_statement=problem, status='WAITING'
            )
            MentoringRequest.objects.filter(pk=req.pk).update(submitted_at=sub_dt, updated_at=sub_dt + timedelta(days=3))
            AvailabilityCheck.objects.create(
                request=req, mentor=mn, status='DECLINED', reason=reason,
                sent_at=sub_dt + timedelta(days=1),
                expires_at=sub_dt + timedelta(days=8),
                responded_at=sub_dt + timedelta(days=3),
            )
            assess_request_priority(req)

        # D) 5 Fresh Requests awaiting IIC review (SUBMITTED / UNDER_REVIEW)
        for s_email, pref_email, pathway, domain, days_ago, status, problem in [
            ('abhishek@ds.study.iitm.ac.in', 'rohan.s@alumni.example.org', 'HIGHER_STUDIES', 'Higher Studies', 1, 'SUBMITTED',
             'Urgent SOP and university shortlisting review needed before my December 15 graduate application deadline in Germany and Switzerland.'),
            ('kiran@ds.study.iitm.ac.in', 'nikhil.c@alumni.example.org', 'JOB', 'Software', 1, 'SUBMITTED',
             'Want guidance on containerizing backend APIs, learning CI/CD workflows, and preparing for junior software / DevOps roles.'),
            ('riya@ds.study.iitm.ac.in', 'neha.s@alumni.example.org', 'JOB', 'Analytics', 0, 'SUBMITTED',
             'Need help structuring case studies from Business Analytics and SQL coursework to stand out in upcoming analyst hiring drives.'),
            ('nikhita@ds.study.iitm.ac.in', 'tanvi.g@alumni.example.org', 'JOB', 'Product', 1, 'SUBMITTED',
             'Preparing for product analyst and APM roles and would appreciate structured feedback on user-funnel teardowns and PRD writing.'),
            ('prateek@ds.study.iitm.ac.in', 'karthik.v@alumni.example.org', 'JOB', 'Data & ML', 0, 'UNDER_REVIEW',
             'Looking for mentorship on packaging my Scikit-learn and FastAPI ML models with automated tests, monitoring, and model cards.'),
        ]:
            st = students_dict[s_email]
            pref = mentors_dict.get(pref_email)
            sub_dt = make_dt(today - timedelta(days=days_ago), 12, 0)
            req = MentoringRequest.objects.create(
                student=st, pathway=pathway, domain=domain,
                background=f'Degree student ({st.student_profile.cgpa} CGPA), completed {", ".join(st.student_profile.courses[:4])}.',
                problem_statement=problem, preferred_mentor=pref, status=status
            )
            MentoringRequest.objects.filter(pk=req.pk).update(submitted_at=sub_dt, updated_at=sub_dt)
            assess_request_priority(req)
            Notification.objects.create(
                recipient=iic, title='New mentoring request',
                message=f'Request #{req.pk} ({domain}) from {st.get_full_name()} is awaiting IIC review.'
            )

        # E) 2 Historical Withdrawn Requests
        for s_email, pathway, domain, days_ago in [
            ('gaurav@ds.study.iitm.ac.in', 'HIGHER_STUDIES', 'Higher Studies', 60),
            ('pallavi@ds.study.iitm.ac.in', 'VENTURE', 'Product', 50),
        ]:
            st = students_dict[s_email]
            sub_dt = make_dt(today - timedelta(days=days_ago), 11, 0)
            req = MentoringRequest.objects.create(
                student=st, pathway=pathway, domain=domain,
                background='Exploring pathways after Diploma completion.',
                problem_statement='Initially exploring this track before deciding to focus on full-time placements first.',
                status='WITHDRAWN'
            )
            MentoringRequest.objects.filter(pk=req.pk).update(submitted_at=sub_dt, updated_at=sub_dt + timedelta(days=2))

        # ------------------------------------------------------------------
        # 7. Open & Resolved Alerts
        # ------------------------------------------------------------------
        if inactive_pair:
            al1 = Alert.objects.create(mentorship=inactive_pair, kind=Alert.Kind.INACTIVITY, period_start=today - timedelta(days=5))
            set_created_at(Alert, al1.pk, make_dt(today - timedelta(days=5)))
            al2 = Alert.objects.create(mentorship=inactive_pair, kind=Alert.Kind.FEEDBACK_DUE, period_start=today - timedelta(days=3))
            set_created_at(Alert, al2.pk, make_dt(today - timedelta(days=3)))

        closed_pairs = list(Mentorship.objects.filter(status='CLOSED')[:3])
        for idx_c, cp in enumerate(closed_pairs):
            res_dt = cp.closed_at - timedelta(days=7)
            al = Alert.objects.create(
                mentorship=cp,
                kind=Alert.Kind.INACTIVITY if idx_c % 2 == 0 else Alert.Kind.FEEDBACK_DUE,
                period_start=(res_dt - timedelta(days=4)).date(),
                resolved_at=res_dt,
            )
            set_created_at(Alert, al.pk, res_dt - timedelta(days=4))

        # ------------------------------------------------------------------
        # 8. Knowledge Articles
        # ------------------------------------------------------------------
        for title, audience, content in KNOWLEDGE_ARTICLES:
            KnowledgeArticle.objects.update_or_create(
                title=title,
                defaults={'audience': audience, 'is_published': True, 'content': content}
            )

        self.stdout.write(self.style.SUCCESS(
            f'Seeded complete Sangam dataset: {User.objects.count()} users, '
            f'{MentorProfile.objects.count()} mentors, {StudentProfile.objects.count()} students, '
            f'{Mentorship.objects.count()} mentorships, {Meeting.objects.count()} meetings, '
            f'{Outcome.objects.count()} outcomes.'
        ))
