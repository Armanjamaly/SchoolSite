def portal(request):
    u = request.user
    if u.is_authenticated and u.role == 'parent':
        from academics.scoping import students_for
        return {'children': students_for(u), 'child_id': request.session.get('child_id')}
    return {}
