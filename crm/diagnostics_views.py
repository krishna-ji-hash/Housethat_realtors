from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.utils import timezone

from . import audit
from .decorators import dashboard_view
from .diagnostics import FAIL, PASS, WARN, run_all


@dashboard_view()
def system_check(request):
    if not request.user.is_superuser:
        raise PermissionDenied("Only administrators can run system checks.")
    include_writes = request.method == "POST"
    results = run_all(request.get_host(), include_writes=include_writes)
    tally = {status: sum(1 for r in results if r.status == status) for status in (PASS, WARN, FAIL)}
    audit.log("diagnostics.run", f"Ran system check ({'with' if include_writes else 'without'} write tests): "
              f"{tally[PASS]} pass, {tally[WARN]} warning, {tally[FAIL]} fail", request=request, security=True)
    return render(request, "crm/system_check.html", {
        "results": results, "tally": tally, "include_writes": include_writes, "ran_at": timezone.now(),
    })
