from django import forms

from .models import Review


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ("rating", "content")

        widgets = {
            "rating": forms.Select(
                choices=[
                    (5, "★★★★★ - Excellent"),
                    (4, "★★★★☆ - Very Good"),
                    (3, "★★★☆☆ - Good"),
                    (2, "★★☆☆☆ - Fair"),
                    (1, "★☆☆☆☆ - Poor"),
                ],
                attrs={
                    "class": "form-select",
                },
            ),
            "content": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 5,
                    "placeholder": "Share your thoughts about this movie...",
                    "maxlength": 2000,
                },
            ),
        }

    def clean_content(self):
        content = self.cleaned_data["content"].strip()

        if len(content) < 10:
            raise forms.ValidationError(
                "Your review must contain at least 10 characters."
            )

        return content