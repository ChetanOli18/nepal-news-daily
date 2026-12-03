from django.shortcuts import render, get_object_or_404
from django.core.paginator import Paginator
from django.db.models import F
from media_gallery.models import PhotoGallery, Video

def get_object_or_none(model, **kwargs):
    return model.objects.filter(**kwargs).first()


def gallery_list_view(request):
    galleries_list = PhotoGallery.objects.filter(status='published').order_by('-created_at')
    paginator = Paginator(galleries_list, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
    }
    return render(request, 'gallery/list.html', context)


def gallery_detail_view(request, slug):
    gallery = get_object_or_none(PhotoGallery, slug=slug, status='published')
    if not gallery:
        return render(request, '404.html', status=404)

    PhotoGallery.objects.filter(id=gallery.id).update(views_count=F('views_count') + 1)
    gallery.refresh_from_db()

    images = gallery.images.all()

    context = {
        'gallery': gallery,
        'images': images,
    }
    return render(request, 'gallery/detail.html', context)


def video_list_view(request):
    videos_list = Video.objects.filter(is_published=True).order_by('-created_at')
    paginator = Paginator(videos_list, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
    }
    return render(request, 'video/list.html', context)
