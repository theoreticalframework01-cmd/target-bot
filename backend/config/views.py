from django.shortcuts import render


def public_offer_view(request):
    """Render the public offer page opened from the Telegram bot."""
    return render(request, "public_offer.html")
