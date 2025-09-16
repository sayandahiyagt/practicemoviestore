from django.shortcuts import render, redirect, get_object_or_404
from .models import Movie, Review, ReviewVote
from django.db.models import Count, Q
from django.contrib.auth.decorators import login_required



def index(request):
    search_term = request.GET.get('search')
    if search_term:
        movies = Movie.objects.filter(name__icontains=search_term)
    else:
        movies = Movie.objects.all()

    # --- NEW: pick the single most-liked review per movie in the current list ---
    # annotate each review with number of likes
    reviews_annotated = (
        Review.objects
        .filter(movie__in=movies)
        .annotate(likes_count=Count('votes', filter=Q(votes__value=ReviewVote.LIKE)))
        .order_by('movie_id', '-likes_count', '-date', 'id')  # best first per movie
    )
    # keep the first review per movie
    top_by_movie = {}
    for r in reviews_annotated:
        if r.movie_id not in top_by_movie:
            top_by_movie[r.movie_id] = r
    top_reviews = list(top_by_movie.values())

    template_data = {}
    template_data['title'] = 'Movies'
    template_data['movies'] = movies
    template_data['top_reviews'] = top_reviews
    return render(request, 'movies/index.html',
                  {'template_data': template_data})


def show(request, id):
    movie = Movie.objects.get(id=id)
    # Add like counts to each review
    reviews_qs = (
        Review.objects
        .filter(movie=movie)
        .annotate(likes_count=Count('votes', filter=Q(votes__value=ReviewVote.LIKE)))
        .order_by('-date')
    )
    # Attach current user's vote (if any) to each review for pre-checking radios
    reviews = list(reviews_qs)
    user_vote_map = {}
    if request.user.is_authenticated:
        user_vote_map = {
            rv.review_id: rv.value
            for rv in ReviewVote.objects.filter(user=request.user, review__movie=movie)
        }
    for r in reviews:
        r.user_vote = user_vote_map.get(r.id)  # 1, -1, or None

    template_data = {}
    template_data['title'] = movie.name
    template_data['movie'] = movie
    template_data['reviews'] = reviews
    return render(request, 'movies/show.html', {'template_data': template_data})


@login_required
def create_review(request, id):
    if request.method == 'POST' and request.POST['comment']!= '':
        movie = Movie.objects.get(id=id)
        review = Review()
        review.comment = request.POST['comment']
        review.movie = movie
        review.user = request.user
        review.save()
        return redirect('movies.show', id=id)
    else:
        return redirect('movies.show', id=id)

@login_required
def edit_review(request, id, review_id):
    review = get_object_or_404(Review, id=review_id)
    if request.user != review.user:
        return redirect('movies.show', id=id)
    if request.method == 'GET':
        template_data = {}
        template_data['title'] = 'Edit Review'
        template_data['review'] = review
        return render(request, 'movies/edit_review.html',
            {'template_data': template_data})
    elif request.method == 'POST' and request.POST['comment'] != '':
        review = Review.objects.get(id=review_id)
        review.comment = request.POST['comment']
        review.save()
        return redirect('movies.show', id=id)
    else:
        return redirect('movies.show', id=id)


@login_required
def delete_review(request, id, review_id):
    review = get_object_or_404(Review, id=review_id, user=request.user)
    review.delete()
    return redirect('movies.show', id=id)


# NEW: like/dislike toggle
@login_required
def review_vote(request, id, review_id):
    review = get_object_or_404(Review, id=review_id, movie_id=id)
    if request.method == "POST":
        choice = request.POST.get("value")  # 'like' or 'dislike'
        if choice not in ("like", "dislike"):
            return redirect('movies.show', id=id)

        desired = ReviewVote.LIKE if choice == "like" else ReviewVote.DISLIKE
        existing = ReviewVote.objects.filter(review=review, user=request.user).first()

        # Toggle behavior: clicking the same option again removes your vote
        if existing and existing.value == desired:
            existing.delete()
        else:
            ReviewVote.objects.update_or_create(
                review=review, user=request.user, defaults={"value": desired}
            )
    return redirect('movies.show', id=id)