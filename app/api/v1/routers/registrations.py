
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.api.v1.dependencies import get_current_user
from app.models import Event, Registration, User
from app.schemas import RegistrationCreate, RegistrationOut

router = APIRouter(prefix="/inscricoes", tags=["Inscrições"])


@router.post("", response_model=RegistrationOut, status_code=status.HTTP_201_CREATED)
def create_registration(
    data: RegistrationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin" and (
        current_user.role != "participante"
        or data.participant_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você só pode realizar inscrições em seu próprio nome.",
        )

    participant = db.get(User, data.participant_id)
    event = db.get(Event, data.event_id)

    if not participant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Participante não encontrado.",
        )

    if participant.role != "participante":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Somente participantes podem realizar inscrições.",
        )

    if not participant.active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário inativo não pode se inscrever.",
        )

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evento não encontrado.",
        )

    if event.status != "ativo":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não é possível se inscrever em evento indisponível.",
        )

    existing_registration = db.query(Registration).filter(
        Registration.participant_id == data.participant_id,
        Registration.event_id == data.event_id,
        Registration.status == "ativa",
    ).first()

    if existing_registration:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuário já está inscrito neste evento.",
        )

    active_count = db.query(Registration).filter(
        Registration.event_id == data.event_id,
        Registration.status == "ativa",
    ).count()

    if active_count >= event.capacity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A capacidade máxima do evento foi atingida.",
        )

    reg = Registration(**data.model_dump())
    db.add(reg)
    db.commit()
    db.refresh(reg)

    return reg


@router.get("", response_model=list[RegistrationOut])
def list_registrations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in ("admin", "organizador"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Somente administradores e organizadores podem consultar todas as inscrições.",
        )

    return db.query(Registration).all()


@router.get("/{registration_id}", response_model=RegistrationOut)
def get_registration(
    registration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reg = db.get(Registration, registration_id)

    if not reg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inscrição não encontrada.",
        )

    if current_user.role not in ("admin", "organizador") and (
        reg.participant_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para consultar esta inscrição.",
        )

    return reg


@router.put("/{registration_id}/cancelar", response_model=RegistrationOut)
def cancel_registration(
    registration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reg = db.get(Registration, registration_id)

    if not reg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inscrição não encontrada.",
        )

    if current_user.role != "admin" and reg.participant_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para cancelar esta inscrição.",
        )

    if reg.status == "cancelada":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A inscrição já está cancelada.",
        )

    reg.status = "cancelada"
    db.commit()
    db.refresh(reg)

    return reg
