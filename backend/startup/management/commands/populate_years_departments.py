from django.core.management.base import BaseCommand
from startup.models import AcademicYear, Department

# Rajalakshmi Engineering College programmes (UG, PG, Ph.D.), in the order shown at sign-up.
# Codes are stored on each student; existing codes (CSE, ECE, ...) are kept as they were.
DEPARTMENTS = [
    # Under Graduate
    ('AERO', 'B.E. Aeronautical Engineering'),
    ('AUTO', 'B.E. Automobile Engineering'),
    ('BME', 'B.E. BioMedical Engineering'),
    ('CIVIL', 'B.E. Civil Engineering'),
    ('CSD', 'B.E. Computer Science & Design'),
    ('CSE', 'B.E. Computer Science & Engineering'),
    ('CSE-CS', 'B.E. Computer Science & Engineering (Cyber Security)'),
    ('EEE', 'B.E. Electrical & Electronics Engineering'),
    ('ECE', 'B.E. Electronics & Communication Engineering'),
    ('MECH', 'B.E. Mechanical Engineering'),
    ('MCT', 'B.E. Mechatronics Engineering'),
    ('RA', 'B.E. Robotics and Automation'),
    ('AIDS', 'B.Tech. Artificial Intelligence & Data Science'),
    ('AIML', 'B.Tech. Artificial Intelligence & Machine Learning'),
    ('BT', 'B.Tech. Bio Technology'),
    ('CHEM', 'B.Tech. Chemical Engineering'),
    ('CSBS', 'B.Tech. Computer Science and Business Systems'),
    ('FT', 'B.Tech. Food Technology'),
    ('IT', 'B.Tech. Information Technology'),
    # Post Graduate
    ('ME-AVI', 'M.E. Avionics'),
    ('ME-COMM', 'M.E. Communication Systems'),
    ('ME-ED', 'M.E. Engineering Design'),
    ('ME-EST', 'M.E. Embedded System Technologies'),
    ('ME-MEDE', 'M.E. Medical Electronics'),
    ('ME-CSE', 'M.E. Computer Science & Engineering'),
    ('MTECH-BT', 'M.Tech. Bio-Technology'),
    ('MTECH-DS', 'M.Tech. Data Science'),
    ('MBA', 'M.B.A. Master of Business Administration'),
    # Ph.D.
    ('PHD-BT', 'Ph.D. Biotechnology'),
    ('PHD-BME', 'Ph.D. Biomedical Engineering'),
    ('PHD-CHEM', 'Ph.D. Chemistry'),
    ('PHD-CSE', 'Ph.D. Computer Science and Engineering'),
    ('PHD-ECE', 'Ph.D. Electronics and Communication Engineering'),
    ('PHD-EEE', 'Ph.D. Electrical and Electronics Engineering'),
    ('PHD-MATHS', 'Ph.D. Mathematics'),
    ('PHD-MECH', 'Ph.D. Mechanical Engineering'),
]

YEARS = [
    ('1', 'First Year'),
    ('2', 'Second Year'),
    ('3', 'Third Year'),
    ('4', 'Fourth Year'),
    ('PHD', 'Ph.D. Research Scholar'),
]


class Command(BaseCommand):
    help = 'Load REC academic years and departments (safe to run again: updates names and order)'

    def handle(self, *args, **options):
        for order, (code, name) in enumerate(YEARS, start=1):
            _, created = AcademicYear.objects.update_or_create(
                code=code, defaults={'name': name, 'order': order, 'is_active': True})
            self.stdout.write(f"{'added  ' if created else 'updated'} year {code}: {name}")
        for order, (code, name) in enumerate(DEPARTMENTS, start=1):
            _, created = Department.objects.update_or_create(
                code=code, defaults={'name': name, 'order': order, 'is_active': True})
            self.stdout.write(f"{'added  ' if created else 'updated'} dept {code}: {name}")
        self.stdout.write(self.style.SUCCESS(
            f'{len(YEARS)} years and {len(DEPARTMENTS)} departments ready'))
