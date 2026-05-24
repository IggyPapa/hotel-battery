from django.db import models

# Create your models here.

class SolarReading(models.Model):
    timestamp = models.DateTimeField(unique=True)
    solar_power = models.FloatField()

    class Meta:
        ordering = ['timestamp']
    
    def __str__(self):
        return f"{self.timestamp}: {self.solar_power:.1f} kW"

class LoadReading(models.Model):
    timestamp = models.DateTimeField(unique=True)
    load_power = models.FloatField()

    class Meta:
        ordering = ['timestamp']
    
    def __str__(self):
        return f"{self.timestamp}: {self.load_power:.1f} kW"

class GridPrice(models.Model):
    timestamp = models.DateTimeField(unique=True)
    price = models.FloatField()

    class Meta:
        ordering = ['timestamp']
    
    def __str__(self):
        return f"{self.timestamp} -> €{self.price}"

class DispatchInterval(models.Model):
    timestamp = models.DateTimeField(unique=True)
    
    solar_power = models.FloatField()
    load_power = models.FloatField()
    grid_power = models.FloatField()
    battery_power = models.FloatField()
    curtailed_power = models.FloatField() 
    # From what I found in Cyprus you can not sell/push surlplus power back to the grid

    soc_pct = models.FloatField() # state of charge in percentage

    #Costs
    price = models.FloatField() # euros / kwh
    cost = models.FloatField() # 
    cost_no_battery = models.FloatField() # counterfactual cost

    class Meta:
        ordering = ['timestamp']
    
    def __str__(self):
        return f"{self.timestamp} SoC={self.soc_pct:.1f}%"