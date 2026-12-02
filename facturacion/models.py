import calendar
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class Cliente(models.Model):
    TIPO_DOCUMENTO = [
        ('V', 'Venezolano'),
        ('E', 'Extranjero'),
        ('J', 'Jurídico'),
        ('G', 'Gubernamental'),
    ]
    tipo_documento = models.CharField(max_length=1, choices=TIPO_DOCUMENTO, default='V')
    identificacion = models.CharField(max_length=15, unique=True, verbose_name="Cédula/RIF")
    nombre_razon_social = models.CharField(max_length=150)
    direccion = models.TextField(blank=True, null=True)
    telefono = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)

    def __str__(self):
        return f"{self.tipo_documento}-{self.identificacion} | {self.nombre_razon_social}"


class Vehiculo(models.Model):
    # --- Datos Técnicos ---
    marca = models.CharField(max_length=50)
    modelo = models.CharField(max_length=50)
    color = models.CharField(max_length=50)
    placa = models.CharField(max_length=20, blank=True, null=True)
    anio = models.IntegerField(verbose_name="Año")
    clase = models.CharField(max_length=50)
    tipo = models.CharField(max_length=50)
    uso = models.CharField(max_length=50)
    transmision = models.CharField(max_length=50)
    tipo_combustible = models.CharField(max_length=50)
    num_puestos = models.IntegerField(verbose_name="N° de Puestos")
    num_ejes = models.IntegerField(verbose_name="N° de Ejes")
    peso_tara = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Peso (Tara)")
    capacidad_carga = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Capacidad de Carga (KG)")

    # --- Identificación ---
    serial_motor = models.CharField(max_length=100, verbose_name="Serial Motor")
    serial_carroceria_niv = models.CharField(max_length=150, verbose_name="Serial Carrocería y NIV")

    # --- Datos de Importación y Nacionalización ---
    certificado_origen = models.CharField(max_length=100, blank=True, null=True, verbose_name="Certificado de Origen")
    servicio = models.CharField(max_length=50, blank=True, null=True)
    puerto_entrada = models.CharField(max_length=100, blank=True, null=True, verbose_name="Puerto de Entrada")
    fecha_liquidacion = models.DateField(blank=True, null=True, verbose_name="Fecha de Liquidación")
    planilla_liquidacion = models.CharField(max_length=100, blank=True, null=True, verbose_name="Planilla de Liquidación")
    fecha_facturacion = models.DateField(blank=True, null=True, verbose_name="Fecha de Facturación")
    factura_adquisicion = models.CharField(max_length=100, blank=True, null=True, verbose_name="Factura de Adquisición")
    refeciv = models.CharField(max_length=100, blank=True, null=True, verbose_name="REFECIV")
    fecha_fin_convenio = models.DateField(blank=True, null=True, verbose_name="Fecha Fin del Convenio")

    # --- MÁQUINA DE ESTADOS DEL INVENTARIO ---
    ESTADOS_VEHICULO = [
        ('Disponible', 'Disponible'),
        ('Apartado', 'Apartado'),
        ('Vendido', 'Vendido'),
    ]
    estado = models.CharField(
        max_length=20,
        choices=ESTADOS_VEHICULO,
        default='Disponible',
        verbose_name='Estatus del Vehículo'
    )

    def __str__(self):
        return f"{self.marca} {self.modelo} - Placa: {self.placa or 'S/P'}"


class Cotizacion(models.Model):
    ESTADO_CHOICES = [
        ('B', 'Borrador'),
        ('E', 'Emitida'),
        ('F', 'Facturada'),
        ('A', 'Anulada'),
    ]
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_emision = models.DateField(default=timezone.now, verbose_name="Fecha de Emisión")
    validez_dias = models.PositiveIntegerField(default=15, verbose_name="Validez (Días)")
    cliente = models.ForeignKey(Cliente, on_delete=models.RESTRICT, related_name='cotizaciones')
    estado = models.CharField(max_length=1, choices=ESTADO_CHOICES, default='B')
    observaciones = models.TextField(blank=True, null=True)

    # Desglose de totales contables
    porcentaje_descuento = models.DecimalField(max_digits=5, decimal_places=2, default=0.00, verbose_name="Descuento (%)")
    monto_descuento = models.DecimalField(max_digits=20, decimal_places=2, default=0.00)
    coletillas = models.TextField(blank=True, null=True, verbose_name="Condiciones y Notas")
    monto_exento = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    base_imponible = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    impuesto_iva = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    total = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Emitido por')

    def actualizar_totales(self):
        items = self.items.all()
        calc_exento = Decimal('0.00')
        calc_imponible = Decimal('0.00')
        tasa_iva = Decimal('0.16')

        for item in items:
            monto_item = item.cantidad * item.precio_unitario
            if item.aplica_iva:
                calc_imponible += monto_item
            else:
                calc_exento += monto_item

        calc_iva = calc_imponible * tasa_iva

        self.monto_exento = calc_exento
        self.base_imponible = calc_imponible
        self.impuesto_iva = calc_iva
        self.total = calc_exento + calc_imponible + calc_iva

        self.save(update_fields=['monto_exento', 'base_imponible', 'impuesto_iva', 'total'])

    def __str__(self):
        return f"Cotización #{self.id} - {self.cliente.nombre_razon_social}"


class ItemCotizacion(models.Model):
    cotizacion = models.ForeignKey(Cotizacion, on_delete=models.CASCADE, related_name='items')
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.SET_NULL, null=True, blank=True)
    descripcion = models.CharField(max_length=255)
    cantidad = models.PositiveIntegerField(default=1)
    precio_unitario = models.DecimalField(max_digits=15, decimal_places=2)
    aplica_iva = models.BooleanField(default=True)


class Factura(models.Model):
    ESTADOS_PAGO = [
        ('PENDIENTE', 'Por Pagar'),
        ('PARCIAL', 'Pago Parcial'),
        ('PAGADA', 'Pagada'),
        ('ANULADA', 'Anulada'),
    ]

    cotizacion = models.OneToOneField(Cotizacion, on_delete=models.RESTRICT, related_name='factura')
    numero_factura = models.CharField(max_length=20, unique=True)
    numero_control = models.CharField(max_length=20, unique=True)
    fecha_emision = models.DateField()
    tasa_cambio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name='Tasa de Cambio (Bs.)',
        default=0.00,
        help_text="Tasa oficial del BCV al momento de emitir la factura"
    )

    estado_pago = models.CharField(max_length=20, choices=ESTADOS_PAGO, default='PENDIENTE')
    porcentaje_pago = models.IntegerField(default=0)

    # --- Configuración del Plan de Financiamiento ---
    monto_inicial = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name="Monto Inicial Pactado"
    )
    cantidad_cuotas = models.PositiveIntegerField(
        default=48,
        verbose_name="Cantidad de Cuotas Mensuales"
    )
    fecha_primera_cuota = models.DateField(
        blank=True,
        null=True,
        verbose_name="Fecha Estimada 1ra Cuota"
    )

    # Totales congelados
    monto_exento = models.DecimalField(max_digits=15, decimal_places=2)
    base_imponible = models.DecimalField(max_digits=15, decimal_places=2)
    impuesto_iva = models.DecimalField(max_digits=15, decimal_places=2)
    total = models.DecimalField(max_digits=15, decimal_places=2)

    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Emitido por')

    coletillas = models.TextField(
        blank=True,
        null=True,
        verbose_name="Coletillas y Condiciones",
        default="1. Esta factura se emite sin tachaduras ni enmendaduras.\n2. Los pagos deben realizarse a nombre de EMVEPRO."
    )

    @property
    def total_pagado(self):
        return self.pagos.aggregate(total=Sum('monto'))['total'] or Decimal('0.00')

    @property
    def saldo_pendiente(self):
        if self.estado_pago == 'ANULADA':
            return Decimal('0.00')
        saldo = (self.total or Decimal('0.00')) - self.total_pagado
        return max(saldo, Decimal('0.00'))

    def recalcular_estado_pago(self):
        if self.estado_pago == 'ANULADA':
            return

        pagado = self.total_pagado
        total = self.total or Decimal('0.00')

        if total <= 0 or pagado <= 0:
            self.porcentaje_pago = 0
            self.estado_pago = 'PENDIENTE'
        elif pagado >= total:
            self.porcentaje_pago = 100
            self.estado_pago = 'PAGADA'
        else:
            self.porcentaje_pago = int((pagado / total) * Decimal('100'))
            self.estado_pago = 'PARCIAL'

        self.save(update_fields=['porcentaje_pago', 'estado_pago'])

    @staticmethod
    def _sumar_meses(fecha_base, meses):
        mes_total = (fecha_base.month - 1) + meses
        anio = fecha_base.year + (mes_total // 12)
        mes = (mes_total % 12) + 1
        dia = min(fecha_base.day, calendar.monthrange(anio, mes)[1])
        return date(anio, mes, dia)

    def generar_cronograma(self):
        """
        Devuelve el plan completo: Pago Inicial + N cuotas mensuales (48 por defecto)
        con fechas estimadas, montos y cruce contra los pagos reales registrados.
        """
        hoy = timezone.localdate()
        total = self.total or Decimal('0.00')
        num_cuotas = self.cantidad_cuotas or 48
        pagos_reales = list(self.pagos.all())

        pago_inicial = next(
            (p for p in pagos_reales if p.tipo_pago == 'INICIAL' or p.numero_cuota == 0),
            None
        )
        pagos_cuotas = {
            p.numero_cuota: p for p in pagos_reales
            if p.tipo_pago == 'CUOTA' and p.numero_cuota > 0
        }

        inicial_pactada = self.monto_inicial or Decimal('0.00')
        if pago_inicial and inicial_pactada == Decimal('0.00'):
            inicial_pactada = pago_inicial.monto

        saldo_financiar = max(total - inicial_pactada, Decimal('0.00'))
        cuota_base = (saldo_financiar / Decimal(num_cuotas)).quantize(Decimal('0.01')) if num_cuotas > 0 else Decimal('0.00')

        cronograma = []
        proxima_marcada = False

        # 1. Tarjeta de Inicial
        fecha_ini = self.fecha_emision
        if pago_inicial:
            estado_ini = 'PAGADA'
        elif fecha_ini < hoy:
            estado_ini = 'VENCIDA'
        else:
            estado_ini = 'PROXIMA'
            proxima_marcada = True

        cronograma.append({
            'tipo_pago': 'INICIAL',
            'numero_cuota': 0,
            'etiqueta': 'Inicial',
            'fecha_estimada': fecha_ini,
            'monto_estimado': inicial_pactada,
            'pago': pago_inicial,
            'estado': estado_ini,
        })

        # 2. Las N cuotas mensuales (48 por defecto)
        fecha_inicio = self.fecha_primera_cuota or self._sumar_meses(self.fecha_emision, 1)
        acumulado_cuotas = Decimal('0.00')

        for i in range(1, num_cuotas + 1):
            fecha_est = self._sumar_meses(fecha_inicio, i - 1)
            if i == num_cuotas:
                monto_est = max(saldo_financiar - acumulado_cuotas, Decimal('0.00'))
            else:
                monto_est = cuota_base
                acumulado_cuotas += cuota_base

            pago_real = pagos_cuotas.get(i)
            if pago_real:
                estado = 'PAGADA'
            elif fecha_est < hoy:
                estado = 'VENCIDA'
            elif not proxima_marcada:
                estado = 'PROXIMA'
                proxima_marcada = True
            else:
                estado = 'PENDIENTE'

            cronograma.append({
                'tipo_pago': 'CUOTA',
                'numero_cuota': i,
                'etiqueta': f'Cuota #{i}',
                'fecha_estimada': fecha_est,
                'monto_estimado': monto_est,
                'pago': pago_real,
                'estado': estado,
            })

        return cronograma

    def save(self, *args, **kwargs):
        if self._state.adding:
            self.cotizacion.estado = 'F'
            self.cotizacion.save()
            # Congelar montos desde la cotización
            self.monto_exento = self.cotizacion.monto_exento
            self.base_imponible = self.cotizacion.base_imponible
            self.impuesto_iva = self.cotizacion.impuesto_iva
            self.total = self.cotizacion.total

        super().save(*args, **kwargs)

    def __str__(self):
        return f"Factura {self.numero_factura} (Control: {self.numero_control})"


class PagoFactura(models.Model):
    TIPOS_PAGO = [
        ('INICIAL', 'Pago Inicial'),
        ('CUOTA', 'Cuota Mensual'),
    ]

    METODOS_PAGO = [
        ('TRANSFERENCIA', 'Transferencia Bancaria'),
        ('PAGO_MOVIL', 'Pago Móvil'),
        ('DIVISAS', 'Efectivo / Divisas'),
        ('ZELLE', 'Zelle / Transferencia Internacional'),
        ('CHEQUE', 'Cheque'),
        ('OTRO', 'Otro'),
    ]

    factura = models.ForeignKey(Factura, on_delete=models.CASCADE, related_name='pagos')
    tipo_pago = models.CharField(
        max_length=15,
        choices=TIPOS_PAGO,
        default='CUOTA',
        verbose_name="Tipo de Pago"
    )
    numero_cuota = models.PositiveIntegerField(default=1, verbose_name="N° de Cuota")
    fecha_pago = models.DateField(default=timezone.now, verbose_name="Fecha de Pago")
    monto = models.DecimalField(max_digits=15, decimal_places=2, verbose_name="Monto Abonado")
    metodo_pago = models.CharField(max_length=20, choices=METODOS_PAGO, default='TRANSFERENCIA', verbose_name="Método de Pago")
    referencia = models.CharField(max_length=100, blank=True, null=True, verbose_name="N° de Referencia")
    observacion = models.CharField(max_length=255, blank=True, null=True, verbose_name="Observación")
    registrado_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Registrado por")
    fecha_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['numero_cuota', 'fecha_pago']
        verbose_name = "Cuota / Pago de Factura"
        verbose_name_plural = "Cuotas / Pagos de Facturas"

    def __str__(self):
        etiqueta = "Pago Inicial" if self.tipo_pago == 'INICIAL' else f"Cuota #{self.numero_cuota}"
        return f"{etiqueta} - Factura {self.factura.numero_factura} ({self.monto})"

