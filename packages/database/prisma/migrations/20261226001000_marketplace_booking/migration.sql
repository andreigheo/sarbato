ALTER TABLE public.rfq_recipients ADD COLUMN position integer NOT NULL DEFAULT 0;

-- The workspace may edit a booking but only its corresponding vendor calendar entry.
CREATE FUNCTION public.weddingos_sync_booking_calendar() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
  IF OLD.status = 'CANCELLED' AND NEW.status = 'CONFIRMED' THEN
    RAISE EXCEPTION 'Cannot confirm a cancelled booking' USING ERRCODE = '23514';
  END IF;
  IF NEW.status = 'CANCELLED' OR NEW.service_start_at IS NULL OR NEW.service_end_at IS NULL THEN
    UPDATE public.vendor_availability_blocks SET deleted_at = now(), updated_at = now(), version = version + 1
      WHERE booking_id = NEW.id AND vendor_organization_id = NEW.vendor_organization_id AND source = 'BOOKING' AND deleted_at IS NULL;
  ELSIF NEW.status IN ('CONFIRMED','IN_PROGRESS') AND
        (OLD.service_start_at IS DISTINCT FROM NEW.service_start_at OR OLD.service_end_at IS DISTINCT FROM NEW.service_end_at) THEN
    INSERT INTO public.vendor_availability_blocks
      (id,vendor_organization_id,booking_id,start_at,end_at,status,source,created_by,created_at,updated_at,version)
      VALUES (NEW.id,NEW.vendor_organization_id,NEW.id,NEW.service_start_at,NEW.service_end_at,'BOOKED','BOOKING',NEW.created_by,now(),now(),1)
      ON CONFLICT (booking_id) DO UPDATE SET start_at=excluded.start_at,end_at=excluded.end_at,
        deleted_at=NULL, updated_at=now(), version=vendor_availability_blocks.version+1
      WHERE vendor_availability_blocks.source='BOOKING' AND vendor_availability_blocks.vendor_organization_id=NEW.vendor_organization_id;
  END IF;
  RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.weddingos_sync_booking_calendar() FROM PUBLIC;
CREATE TRIGGER weddingos_booking_calendar AFTER UPDATE OF status,service_start_at,service_end_at
ON public.vendor_bookings FOR EACH ROW EXECUTE FUNCTION public.weddingos_sync_booking_calendar();
