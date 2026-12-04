import io

import pytest
from sqlalchemy import event
from werkzeug.datastructures import FileStorage

from application.helpers.exceptions import LogicException
from application.methods.import_methods import import_objects, import_submissions
from application.models import Form, FormCategory, Object, ObjectType, Submission
from .fixtures import *


class BoundedStream(io.BytesIO):
    def read(self, size=-1):
        assert 0 < size <= 65536, 'Unbounded CSV read'
        return super().read(size)

    def read1(self, size=-1):
        assert 0 < size <= 65536, 'Unbounded CSV read'
        return super().read1(size)


def upload(text):
    return FileStorage(stream=BoundedStream(text.encode('utf-8')), filename='import.csv')


def test_streaming_object_import_preserves_unicode_quotes_and_updates(app, db_session, test_user):
    kind = ObjectType(name='Students', code='students')
    db_session.add(kind)
    db_session.commit()
    file = upload('name,type,attributes_note\nАнна,students,"Первая строка\nВторая строка"\n')
    assert import_objects(test_user, file) == 'OK'
    assert not file.stream.closed
    obj = Object.query.filter_by(name='Анна').one()
    assert obj.attributes['note'] == 'Первая строка\nВторая строка'
    assert import_objects(test_user, upload('name,type,attributes_note\nАнна,students,Обновлено\n')) == 'OK'
    db_session.refresh(obj)
    assert obj.attributes['note'] == 'Обновлено'
    assert Object.query.count() == 1


def test_import_does_not_keep_every_created_orm_object_alive(app, db_session, test_user):
    db_session.add(ObjectType(name='Students', code='students'))
    db_session.commit()
    retained = []
    def observe(session, context):
        retained.append(sum(isinstance(item, Object) for item in session.identity_map.values()))
    event.listen(db_session(), 'after_flush_postexec', observe)
    try:
        rows = ''.join(f'Person {number},students\n' for number in range(100))
        import_objects(test_user, upload('name,type\n' + rows))
    finally:
        event.remove(db_session(), 'after_flush_postexec', observe)
    assert Object.query.count() == 100
    assert max(retained) < 10


def test_streaming_submission_import_does_not_change_fields(app, db_session, test_user):
    kind = ObjectType(name='Students', code='students')
    obj = Object(name='Анна', type=kind)
    category = FormCategory(name='Forms', common_fields=[])
    form = Form(name='Review', category=category, fields=[{'name': 'Комментарий', 'type': 'text'}])
    db_session.add_all([obj, form])
    db_session.commit()
    file = upload('name,form,Комментарий\nАнна,Review,"Текст\nпродолжение"\n')
    assert import_submissions(test_user, file) == 'OK'
    assert not file.stream.closed
    assert Submission.query.one().fields[0]['answer'] == 'Текст\nпродолжение'


def test_invalid_header_keeps_the_request_stream_open(app, test_user):
    file = upload('wrong,header\nvalue,value\n')
    with pytest.raises(LogicException):
        import_objects(test_user, file)
    assert not file.stream.closed
