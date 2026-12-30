from backend.database.base import Base
from backend.database.session import engine

from backend.models.upload import Upload
from backend.models.detection_result import DetectionResult
from backend.models.user import User
from backend.models.password_reset import PasswordReset
from backend.models.image_report import ImageReport
from backend.models.image_feedback import ImageFeedback, ImageCalibration
from backend.models.text_report import TextReport


def init_db():
    print("Tables in metadata:")
    print(Base.metadata.tables.keys())

    for table in Base.metadata.sorted_tables:
        print(f"Creating/checking table: {table.name}")

    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    init_db()
    print("Database tables created successfully.")