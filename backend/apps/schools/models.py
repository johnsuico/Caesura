from django.db import models


class School(models.Model):
    name = models.CharField(max_length=200, unique=True)
    short_name = models.CharField(max_length=20, blank=True, help_text="e.g. RIVERBEND")
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=50, blank=True)
    zip_code = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SchoolYear(models.Model):
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="school_years")
    start_year = models.PositiveIntegerField(
        help_text="First year of the school year, e.g. 2026 for 2026-27."
    )
    is_current = models.BooleanField(default=False)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_year"]
        constraints = [
            models.UniqueConstraint(fields=["school", "start_year"], name="unique_school_year")
        ]

    def __str__(self):
        return f"{self.school.name} {self.label}"

    @property
    def label(self):
        return f"{self.start_year}-{str(self.start_year + 1)[-2:]}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_current:
            # Exactly one current year per school.
            SchoolYear.objects.filter(school=self.school).exclude(pk=self.pk).update(
                is_current=False
            )

    @classmethod
    def current_for(cls, school):
        return cls.objects.filter(school=school, is_current=True).first()
