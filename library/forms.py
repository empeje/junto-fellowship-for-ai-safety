from django import forms

from core.models import Cohort

from .models import Project, ReuseNote, handoff_fields, sharing_fields


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ("title", *handoff_fields)
        labels = handoff_fields
        widgets = dict.fromkeys(
            ("outcome", "instructions", "evidence", "limitations", "next_step"),
            forms.Textarea(attrs={"rows": 3}),
        )
        help_texts = {
            "artifact": "Use a link or a path relative to the project folder.",
            "reuse_terms": "For example, MIT, CC BY 4.0, or ask the authors before reusing.",
        }

    def clean(self):
        cleaned = super().clean()
        if self.instance.shared_at:
            for field in sharing_fields:
                if field in cleaned and not cleaned[field]:
                    self.add_error(field, "Fill this in to keep the handoff shared.")
        return cleaned


class NewProjectForm(ProjectForm):
    cohort = forms.ModelChoiceField(queryset=Cohort.objects.none(), label="Cohort")
    field_order = ("cohort", "title", *handoff_fields)

    def __init__(self, *args, author, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cohort"].queryset = Cohort.objects.filter(memberships__user=author, memberships__is_active=True)
        first_two = list(self.fields["cohort"].queryset[:2])
        if len(first_two) == 1:
            self.fields["cohort"].initial = first_two[0]


class ReuseForm(forms.ModelForm):
    class Meta:
        model = ReuseNote
        fields = ("note",)
        labels = {"note": "What did you try and learn?"}
        help_texts = {"note": "The project author can read this note. Everyone else sees only the number of reuse reports."}
        widgets = {"note": forms.Textarea(attrs={"rows": 3})}


class SharingForm(forms.Form):
    has_permission = forms.BooleanField(label="I have permission to share this work with the Junto workspace.")
