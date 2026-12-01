from django.contrib.auth.models import User
from django.db import models
from django.db.models import Sum
from decimal import Decimal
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
    METODOS_PAGO = [
        ('TRANSFERENCIA', 'Transferencia Bancaria'),
        ('PAGO_MOVIL', 'Pago Móvil'),
        ('DIVISAS', 'Efectivo / Divisas'),
        ('ZELLE', 'Zelle / Transferencia Internacional'),
        ('CHEQUE', 'Cheque'),
        ('OTRO', 'Otro'),
    ]

    factura = models.ForeignKey(Factura, on_delete=models.CASCADE, related_name='pagos')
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
        return f"Cuota #{self.numero_cuota} - Factura {self.factura.numero_factura} ({self.monto})"


