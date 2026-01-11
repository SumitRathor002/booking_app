# In rate_limiting.py
from rest_framework.throttling import SimpleRateThrottle

class IPBasedRateThrottle(SimpleRateThrottle):
    scope = 'hotel_search'
    
    def get_cache_key(self, request, view):
        # get real IP (handles proxies)
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        if xff:
            ip = xff.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR')
        
        return self.cache_format % {
            'scope': self.scope,
            'ident': ip
        }

