"""Marca todos los certificados de proyecto como ENTREGADOS.

Uso:
    python manage.py entregar_certificados_proyecto [--evento ID] [--operador ID]

Si no se especifica --evento, se procesa el evento activo.
Si no se especifica --operador, se usa el primer administrador activo.
"""
from datetime import datetime

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.certificados.models import CertificadoProyecto
from apps.eventos.models import Evento
from apps.usuarios.models import Usuario


class Command(BaseCommand):
    help = 'Marca todos los certificados de proyecto como ENTREGADOS (1 por proyecto).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--evento',
            type=int,
            default=None,
            help='ID del evento a procesar. Si se omite, se usa el evento activo.',
        )
        parser.add_argument(
            '--operador',
            type=int,
            default=None,
            help='ID del usuario operador que registra la entrega. Si se omite, se usa el primer ADMINISTRADOR activo.',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            default=False,
            help='Solo muestra lo que se haría sin modificar la base de datos.',
        )

    def handle(self, *args, **options):
        evento_id = options.get('evento')
        operador_id = options.get('operador')
        dry_run = options.get('dry_run', False)

        # Evento
        if evento_id:
            try:
                evento = Evento.objects.get(pk=evento_id)
            except Evento.DoesNotExist:
                self.stderr.write(self.style.ERROR(f'No existe el evento con ID {evento_id}.'))
                return
        else:
            evento = Evento.objects.filter(activo=True).first()
            if not evento:
                self.stderr.write(self.style.ERROR('No hay eventos activos. Usa --evento ID.'))
                return

        # Operador
        operador = None
        if operador_id:
            try:
                operador = Usuario.objects.get(pk=operador_id, is_active=True)
            except Usuario.DoesNotExist:
                self.stderr.write(self.style.ERROR(f'No existe el operador activo con ID {operador_id}.'))
                return
        else:
            operador = Usuario.objects.filter(is_active=True, rol_sistema='ADMINISTRADOR').first()

        ahora = timezone.now()

        qs = CertificadoProyecto.objects.filter(evento=evento)
        total = qs.count()

        if total == 0:
            self.stdout.write(self.style.WARNING(
                f'No hay certificados de proyecto para el evento "{evento.nombre}".'
            ))
            # Verificar si hay proyectos sin certificado creado
            from apps.proyectos.models import Proyecto
            proy_sin_cert = Proyecto.objects.filter(evento=evento).exclude(
                certificado__isnull=False
            ).count()
            if proy_sin_cert:
                self.stdout.write(self.style.WARNING(
                    f'Hay {proy_sin_cert} proyectos sin certificado generado. '
                    f'Registra primero los certificados de proyecto.'
                ))
            return

        pendientes = qs.filter(estado='PENDIENTE')
        n_pendientes = pendientes.count()
        ya_entregados = total - n_pendientes

        self.stdout.write(
            f'Evento: {evento.nombre}\n'
            f'  Certificados de proyecto: {total}\n'
            f'  Ya entregados: {ya_entregados}\n'
            f'  Pendientes por entregar: {n_pendientes}'
        )

        if dry_run:
            self.stdout.write(self.style.WARNING('[DRY-RUN] No se realizaron cambios.'))
            return

        actualizados = 0
        for cp in pendientes:
            cp.estado = 'ENTREGADO'
            if not cp.fecha_hora_entrega:
                cp.fecha_hora_entrega = ahora
            if not cp.operador_id and operador:
                cp.operador = operador
            cp.save(update_fields=['estado', 'fecha_hora_entrega', 'operador', 'medio'])
            actualizados += 1

        self.stdout.write(self.style.SUCCESS(
            f'Se marcaron {actualizados} certificado(s) de proyecto como ENTREGADOS '
            f'en el evento "{evento.nombre}".'
        ))
