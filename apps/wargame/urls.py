from django.urls import path

from . import views

urlpatterns = [
    path("api/create/", views.api_create),
    path("api/battlefields/", views.api_list_battlefields),
    path("api/battlefields/save/", views.api_save_battlefield),
    path("api/battlefields/delete/", views.api_delete_battlefield),
    path("api/battlefields/<str:battlefield_id>/", views.api_get_battlefield),
    path("api/list_games/", views.api_list_games),
    path("api/load_game/", views.api_load_game),
    path("api/delete_game/", views.api_delete_game),
    path("api/update_game_name/", views.api_rename_game),
    path("api/<str:game_id>/phase/", views.api_phase),
    path("api/<str:game_id>/player_view/", views.api_player_view),
    path("api/<str:game_id>/referee_view/", views.api_referee_view),
    path("api/<str:game_id>/submit_orders/", views.api_submit_orders),
    path("api/<str:game_id>/end_round/", views.api_end_round),
    path("api/<str:game_id>/run_ai_red/", views.api_run_ai_red),
    path("api/<str:game_id>/run_ai_blue/", views.api_run_ai_blue),
    path("api/<str:game_id>/resolve_round/", views.api_resolve_round),
    path("api/content/extract/", views.api_extract_content),
]
