from django.urls import path, include
from rest_framework.routers import DefaultRouter
from core.views.auth_views import (
    register_view, login_view, logout_view, profile_view,
    change_password_view, toggle_theme_view
)
from core.views.dashboard_views import dashboard_view
from core.views.contact_views import (
    contact_list_view, contact_add_view, contact_edit_view, contact_delete_view,
    contact_import_view, contact_export_view, category_add_view, contact_detail_api
)
from core.views.message_views import (
    message_list_view, send_message_view, message_retry_view, message_delete_view,
    bulk_message_view, template_list_view, template_add_view, template_edit_view,
    template_delete_view, template_detail_api, send_whatsapp_template_view
)
from core.views.otp_views import otp_list_view, otp_send_view, otp_verify_view, otp_resend_view, otp_status_api
from core.views.chatbot_views import (
    chatbot_list_view, chatbot_add_view, chatbot_edit_view, chatbot_detail_view,
    chatbot_delete_view, rule_add_view, rule_delete_view,
    chatbot_simulator_view, chatbot_chat_api
)
from core.views.notification_views import (
    notification_list_view, notification_send_view, notification_mark_read_view,
    notification_mark_all_read_view, notification_delete_view
)
from core.views.analytics_views import analytics_view, analytics_data_api
from core.views.api_config_views import (
    api_config_view, api_config_save_view, api_test_connection_view,
    webhook_simulate_view, webhook_receive_view
)
from core.views.recipient_views import (
    recipient_list_view, add_recipient_view,
    remove_recipient_view, test_recipient_view
)
from core.views.api_views import (
    ContactViewSet, ContactCategoryViewSet, MessageViewSet, MessageTemplateViewSet,
    OTPRequestViewSet, ChatbotViewSet, NotificationViewSet, ActivityLogViewSet,
    api_send_message, api_generate_otp, api_verify_otp, api_chatbot_query, api_analytics
)

# DRF Router
router = DefaultRouter()
router.register(r'contacts', ContactViewSet, basename='api-contacts')
router.register(r'contact-categories', ContactCategoryViewSet, basename='api-categories')
router.register(r'messages', MessageViewSet, basename='api-messages')
router.register(r'templates', MessageTemplateViewSet, basename='api-templates')
router.register(r'otps', OTPRequestViewSet, basename='api-otps')
router.register(r'chatbots', ChatbotViewSet, basename='api-chatbots')
router.register(r'notifications', NotificationViewSet, basename='api-notifications')
router.register(r'activity-logs', ActivityLogViewSet, basename='api-logs')

urlpatterns = [
    # Auth
    path('auth/register/', register_view, name='register'),
    path('auth/login/', login_view, name='login'),
    path('auth/logout/', logout_view, name='logout'),
    path('auth/profile/', profile_view, name='profile'),
    path('auth/change-password/', change_password_view, name='change_password'),
    path('auth/toggle-theme/', toggle_theme_view, name='toggle_theme'),

    # Dashboard
    path('dashboard/', dashboard_view, name='dashboard'),

    # Contacts
    path('contacts/', contact_list_view, name='contact_list'),
    path('contacts/add/', contact_add_view, name='contact_add'),
    path('contacts/<int:pk>/edit/', contact_edit_view, name='contact_edit'),
    path('contacts/<int:pk>/delete/', contact_delete_view, name='contact_delete'),
    path('contacts/<int:pk>/json/', contact_detail_api, name='contact_detail_api'),
    path('contacts/import/', contact_import_view, name='contact_import'),
    path('contacts/export/', contact_export_view, name='contact_export'),
    path('contacts/category/add/', category_add_view, name='category_add'),

    # Messages
    path('messages/', message_list_view, name='message_list'),
    path('messages/send/', send_message_view, name='send_message'),
    path('messages/send-template/', send_whatsapp_template_view, name='send_whatsapp_template'),
    path('messages/<int:pk>/retry/', message_retry_view, name='message_retry'),
    path('messages/<int:pk>/delete/', message_delete_view, name='message_delete'),
    path('messages/bulk/', bulk_message_view, name='bulk_message'),

    # Templates
    path('templates/', template_list_view, name='template_list'),
    path('templates/add/', template_add_view, name='template_add'),
    path('templates/<int:pk>/edit/', template_edit_view, name='template_edit'),
    path('templates/<int:pk>/delete/', template_delete_view, name='template_delete'),
    path('templates/<int:pk>/json/', template_detail_api, name='template_detail_api'),

    # OTP
    path('otp/', otp_list_view, name='otp_list'),
    path('otp/send/', otp_send_view, name='otp_send'),
    path('otp/verify/', otp_verify_view, name='otp_verify'),
    path('otp/<int:pk>/resend/', otp_resend_view, name='otp_resend'),
    path('otp/<int:pk>/status/', otp_status_api, name='otp_status_api'),

    # Chatbot
    path('chatbot/', chatbot_list_view, name='chatbot_list'),
    path('chatbot/add/', chatbot_add_view, name='chatbot_add'),
    path('chatbot/<int:pk>/', chatbot_detail_view, name='chatbot_detail'),
    path('chatbot/<int:pk>/edit/', chatbot_edit_view, name='chatbot_edit'),
    path('chatbot/<int:pk>/delete/', chatbot_delete_view, name='chatbot_delete'),
    path('chatbot/<int:pk>/simulator/', chatbot_simulator_view, name='chatbot_simulator'),
    path('chatbot/<int:pk>/chat/', chatbot_chat_api, name='chatbot_chat_api'),
    path('chatbot/<int:bot_pk>/rules/add/', rule_add_view, name='rule_add'),
    path('chatbot/rules/<int:pk>/delete/', rule_delete_view, name='rule_delete'),

    # Notifications
    path('notifications/', notification_list_view, name='notification_list'),
    path('notifications/send/', notification_send_view, name='notification_send'),
    path('notifications/<int:pk>/read/', notification_mark_read_view, name='notification_mark_read'),
    path('notifications/read-all/', notification_mark_all_read_view, name='notification_mark_all_read'),
    path('notifications/<int:pk>/delete/', notification_delete_view, name='notification_delete'),

    # Analytics
    path('analytics/', analytics_view, name='analytics'),
    path('analytics/data/', analytics_data_api, name='analytics_data'),

    # API Configuration
    path('api-integration/', api_config_view, name='api_config'),
    path('api-integration/save/', api_config_save_view, name='api_config_save'),
    path('api-integration/test/', api_test_connection_view, name='api_test_connection'),
    path('api-integration/webhook/simulate/', webhook_simulate_view, name='webhook_simulate'),
    path('webhook/', webhook_receive_view, name='webhook_receive'),

    # WhatsApp Recipients
    path('recipients/', recipient_list_view, name='recipient_list'),
    path('recipients/add/', add_recipient_view, name='add_recipient'),
    path('recipients/remove/', remove_recipient_view, name='remove_recipient'),
    path('recipients/test/', test_recipient_view, name='test_recipient'),

    # REST API
    path('api/v1/', include(router.urls)),
    path('api/v1/messages/send/', api_send_message, name='api_send_message'),
    path('api/v1/otp/generate/', api_generate_otp, name='api_generate_otp'),
    path('api/v1/otp/verify/', api_verify_otp, name='api_verify_otp'),
    path('api/v1/chatbot/query/', api_chatbot_query, name='api_chatbot_query'),
    path('api/v1/analytics/', api_analytics, name='api_analytics'),
    path('api/v1/auth/', include('rest_framework.urls')),
]
