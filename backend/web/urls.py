from django.urls import path, re_path

from web.views.friend.get_list import GetListFriendView
from web.views.friend.get_or_create import GetOrCreateFriendView
from web.views.friend.message.asr.asr import ASRView
from web.views.friend.message.chat.chat import MessageChatAPIView
from web.views.friend.message.chat.get_history import GetHistoryView
from web.views.friend.remove import RemoveFriendView
from web.views.homepage.homeindex import HomeIndexView
from web.views.index import index
from web.views.user.account.getUserInfo import GetUserInfo
from web.views.user.account.login import LoginView
from web.views.user.account.logout import LogoutView
from web.views.user.account.refreshtoken import RefreshTokenView
from web.views.user.account.register import RegisterView
from web.views.user.profile.update import UpdateProfileView
from web.views.character.create import CreateCharacterView
from web.views.character.update import UpdateCharacterView
from web.views.character.remove import RemoveCharacterView
from web.views.character.get_single import GetSingleCharacterView
from web.views.character.get_list import GetListCharacterView

urlpatterns = [
    # 这里Django做URL匹配前，会先把请求路径的开头/剥掉再去做匹配。vue项目加上/
    path('api/user/account/login/', LoginView.as_view()),
    path('api/user/account/logout/', LogoutView.as_view()),
    path('api/user/account/register/', RegisterView.as_view()),
    path('api/user/account/refresh_token/', RefreshTokenView.as_view()),
    path('api/user/account/get_user_info/', GetUserInfo.as_view()),
    path('api/user/profile/update/', UpdateProfileView.as_view()),

    path('api/character/create/', CreateCharacterView.as_view()),
    path('api/character/update/', UpdateCharacterView.as_view()),
    path('api/character/remove/', RemoveCharacterView.as_view()),
    path('api/character/get_single/', GetSingleCharacterView.as_view()),
    path('api/character/get_list/', GetListCharacterView.as_view()),

    path('api/homepage/index/', HomeIndexView.as_view()),
    path('api/friend/get_or_create/', GetOrCreateFriendView.as_view()),
    path('api/friend/remove/', RemoveFriendView.as_view()),
    path('api/friend/get_list/', GetListFriendView.as_view()),
    path('api/friend/message/chat/', MessageChatAPIView.as_view()),
    path('api/friend/message/get_history/', GetHistoryView.as_view()),
    path('api/friend/message/asr/asr/', ASRView.as_view()),

    path('', index, name='index'),

    # 除了媒体文件、静态文件和资产文件，其他所有请求都返回index,交给vue前端处理url
    re_path(r'^(?!media/|static/|assets/).*$', index)
]
